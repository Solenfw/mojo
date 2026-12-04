import React, { useCallback, useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Undo2, Trash2, CheckCircle, ChevronLeft, Info, AlertCircle, ListOrdered } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { getLevelLessons } from '@/features/curriculum/api';
import { getActiveLevel } from '@/features/curriculum/use-level';
import type { EvaluateWritingData, KanjiPracticeRead, StrokeResult } from '@/types/api.generated';
import { evaluateWriting, getKanjiPractice } from './api';
import { StrokeOrderHint } from './stroke-order-hint';

const WRITING_PASS_SCORE = 60;
const SIZE = 400; // canvas pixels; strokes are recorded in this space whatever size it's shown at
const MODEL_BOX = 109; // KanjiVG's coordinate box
const INK = '#00236f';
const STATUS_COLOR: Record<StrokeResult['status'], string> = {
  good: 'rgba(16, 185, 129, 0.35)',
  off: 'rgba(239, 68, 68, 0.55)',
  reversed: 'rgba(239, 68, 68, 0.55)',
  order: 'rgba(245, 158, 11, 0.6)',
  missing: 'rgba(239, 68, 68, 0.55)',
};

type Stroke = number[][];

const drawLine = (ctx: CanvasRenderingContext2D, points: number[][], scale = 1) => {
  if (!points.length) return;
  ctx.beginPath();
  ctx.moveTo(points[0][0] * scale, points[0][1] * scale);
  for (const [x, y] of points.slice(1)) ctx.lineTo(x * scale, y * scale);
  if (points.length === 1) ctx.lineTo(points[0][0] * scale + 0.1, points[0][1] * scale); // a tap still shows a dot
  ctx.stroke();
};

export const KanjiCanvas = ({ onBack }: { onBack: () => void }) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drawing = useRef<Stroke | null>(null);
  const [strokes, setStrokes] = useState<Stroke[]>([]);
  const [practices, setPractices] = useState<KanjiPracticeRead[]>([]);
  const [targetKanji, setTargetKanji] = useState<KanjiPracticeRead | null>(null);
  const [feedback, setFeedback] = useState<EvaluateWritingData | null>(null);
  const [showHint, setShowHint] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isLoadingPractices, setIsLoadingPractices] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const loadPractices = async () => {
      try {
        const level = await getActiveLevel();
        const lessons = await getLevelLessons(level.id);
        const practiceRefs = lessons.flatMap((lesson) => lesson.kanjiPractices);
        const loadedPractices = await Promise.all(practiceRefs.map((practice) => getKanjiPractice(practice.id)));
        setPractices(loadedPractices);
        setTargetKanji(loadedPractices[0] ?? null);
        setError(null);
      } catch (err) {
        console.error('Failed to load kanji practices:', err);
        setError(err instanceof Error ? err.message : 'Unable to load kanji practices.');
      } finally {
        setIsLoadingPractices(false);
      }
    };
    void loadPractices();
  }, []);

  /** Paint everything: guide lines, the model (after a check, coloured by result), then the learner's strokes. */
  const redraw = useCallback(
    (extra?: Stroke) => {
      const ctx = canvasRef.current?.getContext('2d');
      if (!ctx) return;
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, SIZE, SIZE);
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';

      ctx.setLineDash([6, 6]);
      ctx.strokeStyle = '#e5e7eb';
      ctx.lineWidth = 1;
      drawLine(ctx, [[SIZE / 2, 0], [SIZE / 2, SIZE]]);
      drawLine(ctx, [[0, SIZE / 2], [SIZE, SIZE / 2]]);
      ctx.setLineDash([]);

      if (feedback && targetKanji?.strokes.length) {
        const scale = SIZE / MODEL_BOX;
        ctx.lineWidth = 14;
        targetKanji.strokes.forEach((stroke, index) => {
          const status = feedback.strokes[index]?.status ?? 'good';
          ctx.strokeStyle = STATUS_COLOR[status];
          drawLine(ctx, stroke, scale);
          if (status !== 'good') {
            ctx.fillStyle = '#b91c1c';
            ctx.font = 'bold 18px sans-serif';
            ctx.fillText(String(index + 1), stroke[0][0] * scale - 18, stroke[0][1] * scale - 6);
          }
        });
      }

      ctx.strokeStyle = INK;
      ctx.lineWidth = 8;
      for (const stroke of extra ? [...strokes, extra] : strokes) drawLine(ctx, stroke);
    },
    [strokes, feedback, targetKanji],
  );

  useEffect(() => redraw(), [redraw]);

  const point = (event: React.PointerEvent<HTMLCanvasElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    return [
      Math.round(((event.clientX - rect.left) * SIZE) / rect.width),
      Math.round(((event.clientY - rect.top) * SIZE) / rect.height),
    ];
  };

  const startStroke = (event: React.PointerEvent<HTMLCanvasElement>) => {
    event.currentTarget.setPointerCapture(event.pointerId);
    if (feedback) setFeedback(null); // drawing again starts a new attempt view
    drawing.current = [point(event)];
    redraw(drawing.current);
  };

  const continueStroke = (event: React.PointerEvent<HTMLCanvasElement>) => {
    if (!drawing.current) return;
    drawing.current.push(point(event));
    redraw(drawing.current);
  };

  const endStroke = () => {
    const stroke = drawing.current;
    drawing.current = null;
    if (stroke) setStrokes((current) => [...current, stroke]);
  };

  const clearCanvas = () => {
    setStrokes([]);
    setFeedback(null);
  };

  const undoStroke = () => {
    setStrokes((current) => current.slice(0, -1));
    setFeedback(null);
  };

  const handleAnalyze = async () => {
    if (!targetKanji || !strokes.length) return;
    setIsAnalyzing(true);
    setFeedback(null);
    setError(null);
    try {
      setFeedback(await evaluateWriting({ kanjiPracticeId: targetKanji.id, strokes }));
    } catch (err) {
      console.error('Failed to check the writing:', err);
      setError(err instanceof Error ? err.message : 'Unable to check your writing.');
    } finally {
      setIsAnalyzing(false);
    }
  };

  const passed = feedback ? feedback.score >= WRITING_PASS_SCORE : false;

  return (
    <div className="max-w-4xl mx-auto space-y-6 py-4">
      <div className="flex items-center justify-between">
        <Button variant="ghost" className="gap-2 text-muted-foreground hover:text-primary" onClick={onBack}>
          <ChevronLeft className="w-4 h-4" />
          Back to Dashboard
        </Button>
        <Badge variant="outline" className="bg-primary/5 text-primary border-primary/10">Kanji Mastery Series</Badge>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-start">
        <div className="space-y-6">
          <Card className="overflow-hidden border-none shadow-sm bg-muted/30">
            <CardHeader className="bg-primary text-white p-6">
              <div className="flex justify-between items-center">
                <div>
                  <CardTitle className="text-4xl font-jp">{targetKanji?.kanji ?? 'Loading…'}</CardTitle>
                  <p className="text-sm opacity-80">{targetKanji?.title}</p>
                </div>
              </div>
            </CardHeader>
            <CardContent className="p-0 flex items-center justify-center bg-gray-100 border-x">
              <canvas
                ref={canvasRef}
                width={SIZE}
                height={SIZE}
                className="cursor-crosshair touch-none bg-white w-full max-w-100"
                onPointerDown={startStroke}
                onPointerMove={continueStroke}
                onPointerUp={endStroke}
                onPointerCancel={endStroke}
              />
            </CardContent>
            <div className="p-4 border border-t-0 bg-white flex justify-between rounded-b-xl">
              <Button variant="outline" size="sm" onClick={undoStroke} disabled={!strokes.length} className="gap-2">
                <Undo2 className="w-4 h-4" />
                Undo stroke
              </Button>
              <Button variant="outline" size="sm" onClick={clearCanvas} disabled={!strokes.length} className="gap-2">
                <Trash2 className="w-4 h-4" />
                Clear
              </Button>
            </div>
          </Card>
          <p className="text-[10px] text-muted-foreground text-center">
            Stroke data:{' '}
            <a href="https://kanjivg.tagaini.net" target="_blank" rel="noopener noreferrer" className="underline">
              KanjiVG
            </a>{' '}
            by Ulrich Apel and contributors (CC BY-SA 3.0).
          </p>
        </div>

        <div className="space-y-6">
          <div className="p-6 bg-white rounded-3xl border shadow-sm space-y-6">
            <div className="space-y-2">
              <h3 className="font-bold flex items-center gap-2">
                <Info className="w-4 h-4 text-primary" />
                Writing Guide
              </h3>
              <p className="text-sm text-muted-foreground leading-relaxed">
                Write the kanji one stroke at a time, in the correct order. Each stroke is checked for its order,
                direction, shape and position.
              </p>
              {targetKanji && targetKanji.strokes.length > 0 && (
                <Button variant="ghost" size="sm" className="gap-2 -ml-2" onClick={() => setShowHint((value) => !value)}>
                  <ListOrdered className="w-4 h-4" />
                  {showHint ? 'Hide stroke order' : 'Show stroke order'}
                </Button>
              )}
              {showHint && targetKanji && targetKanji.strokes.length > 0 && (
                <StrokeOrderHint key={targetKanji.id} strokes={targetKanji.strokes} />
              )}
            </div>

            <Button
              className="w-full h-14 text-lg bg-primary hover:bg-primary/90 shadow-lg shadow-primary/20"
              onClick={handleAnalyze}
              disabled={isAnalyzing || !targetKanji || !strokes.length}
            >
              {isAnalyzing ? 'Checking...' : 'Check my writing'}
            </Button>

            <AnimatePresence>
              {feedback && (
                <motion.div
                  initial={{ opacity: 0, height: 0, y: -10 }}
                  animate={{ opacity: 1, height: 'auto', y: 0 }}
                  exit={{ opacity: 0, height: 0 }}
                  className={`p-5 rounded-2xl border text-sm ${passed ? 'bg-emerald-50 border-emerald-100 text-emerald-800' : 'bg-red-50 border-red-100 text-red-800'}`}
                >
                  <div className="flex items-center justify-between mb-3">
                    <div className="font-bold flex items-center gap-2">
                      {passed ? <CheckCircle className="w-5 h-5 text-emerald-500" /> : <AlertCircle className="w-5 h-5 text-red-500" />}
                      Stroke check
                    </div>
                    <span className={`font-black text-lg ${passed ? 'text-emerald-600' : 'text-red-600'}`}>
                      {feedback.score}/100
                    </span>
                  </div>
                  <p className="leading-relaxed font-medium">{feedback.feedback}</p>
                  {feedback.strokes.some((stroke) => stroke.status !== 'good') && (
                    <p className="mt-2 text-xs opacity-80">
                      The correct kanji is drawn behind yours: numbered red strokes need work, amber ones are out of order.
                    </p>
                  )}

                  {feedback.xpEarned > 0 && (
                    <div className="mt-3 pt-3 border-t border-current/10 font-bold text-emerald-600 flex justify-between items-center">
                      <span>XP Awarded</span>
                      <span className="bg-emerald-500 text-white px-2 py-0.5 rounded text-xs">+{feedback.xpEarned} XP</span>
                    </div>
                  )}
                </motion.div>
              )}
            </AnimatePresence>

            {error && <p className="text-sm font-bold text-destructive">{error}</p>}

            <div className="pt-6 border-t border-gray-100">
              <p className="text-[10px] uppercase font-bold text-muted-foreground mb-4 tracking-widest text-center">Practice Queue</p>
              <div className="flex max-h-36 flex-wrap justify-center gap-3 overflow-y-auto p-1">
                {practices.map((practice) => (
                  <button
                    key={practice.id}
                    className={`w-12 h-12 shrink-0 rounded-xl border-2 transition-all font-jp text-xl flex items-center justify-center ${
                      targetKanji?.id === practice.id ? 'border-primary bg-primary/5 text-primary shadow-sm' : 'border-gray-100 hover:border-primary/40 text-gray-500'
                    }`}
                    onClick={() => {
                      setTargetKanji(practice);
                      setShowHint(false);
                      clearCanvas();
                    }}
                  >
                    {practice.kanji}
                  </button>
                ))}
              </div>
              {isLoadingPractices && <p className="mt-3 text-center text-xs text-muted-foreground">Loading kanji practices...</p>}
              {!isLoadingPractices && practices.length === 0 && !error && (
                <p className="mt-3 text-center text-xs text-muted-foreground">No kanji practices are available yet.</p>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

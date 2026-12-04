'use client';

import { useEffect, useState } from 'react';
import { Play } from 'lucide-react';
import { Button } from '@/components/ui/button';

const BOX = 109; // KanjiVG's coordinate box
const STROKE_MS = 650;

const toPoints = (stroke: number[][]) => stroke.map(([x, y]) => `${x},${y}`).join(' ');

/**
 * The model kanji drawn stroke by stroke, each numbered where it starts. Plays once when opened; Replay
 * starts it again.
 */
export const StrokeOrderHint = ({ strokes }: { strokes: number[][][] }) => {
  const [shown, setShown] = useState(0);
  const [run, setRun] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => {
      setShown((count) => {
        if (count >= strokes.length) clearInterval(timer);
        return Math.min(count + 1, strokes.length);
      });
    }, STROKE_MS);
    return () => clearInterval(timer);
  }, [strokes, run]);

  const replay = () => {
    setShown(0);
    setRun((value) => value + 1);
  };

  return (
    <div className="flex items-center gap-4">
      <svg viewBox={`0 0 ${BOX} ${BOX}`} className="w-32 h-32 shrink-0 rounded-xl border bg-white" aria-label="Stroke order">
        <path d={`M${BOX / 2} 0V${BOX}M0 ${BOX / 2}H${BOX}`} stroke="#e5e7eb" strokeDasharray="3 3" />
        {strokes.slice(0, shown).map((stroke, index) => (
          <polyline
            key={`${run}-${index}`}
            points={toPoints(stroke)}
            pathLength={1}
            fill="none"
            stroke={index === shown - 1 ? 'var(--color-accent)' : 'var(--color-primary)'}
            strokeWidth={4}
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeDasharray={1}
            style={{ animation: `draw-stroke ${STROKE_MS * 0.8}ms ease-out forwards` }}
          />
        ))}
        {strokes.slice(0, shown).map((stroke, index) => (
          <text
            key={`n-${run}-${index}`}
            x={stroke[0][0] - 4}
            y={stroke[0][1] - 3}
            fontSize={8}
            fontWeight={700}
            fill="#6b7280"
          >
            {index + 1}
          </text>
        ))}
      </svg>
      <div className="space-y-2">
        <p className="text-xs text-muted-foreground">
          {strokes.length} strokes. Each number marks where its stroke starts.
        </p>
        <Button variant="outline" size="sm" className="gap-2" onClick={replay}>
          <Play className="w-3.5 h-3.5" /> Replay
        </Button>
      </div>
    </div>
  );
};

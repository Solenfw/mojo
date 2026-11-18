'use client';

import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import Link from 'next/link';
import {
  ChevronRight,
  Book,
  CheckCircle2,
  ChevronLeft,
  Trophy,
  BookOpen,
  Eye,
  EyeOff,
  XCircle,
  RotateCcw,
  Library,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent } from '@/components/ui/card';
import { getLevelLessons } from '@/features/curriculum/api';
import { getActiveLevel } from '@/features/curriculum/use-level';
import { getLessonVocabulary } from '@/features/vocabulary/api';
import type {
  LessonDetailRead,
  ReadingPassageRead,
  SubmitReadingAttemptData,
  VocabularyRead,
} from '@/types/api.generated';
import { getPassage, PASSAGE_PARAM, submitReadingAttempt } from './api';

interface ReadingPractice {
  passageId: number;
  passageTitle: string | null;
  lessonId: number;
  lessonTitle: string;
  lessonDifficulty: string | null;
  estimatedMinutes: number | null;
  passed: boolean;
}

type GlossaryEntry = Pick<VocabularyRead, 'kana' | 'kanji' | 'romaji' | 'meaning'>;

interface ReadingViewData {
  passage: ReadingPassageRead;
  lessonId: number;
  lessonTitle: string;
  difficulty: string;
  words: Record<string, GlossaryEntry>;
}

const toReadingPractice = (lesson: LessonDetailRead): ReadingPractice[] =>
  lesson.readingPassages.map((passage) => ({
    passageId: passage.id,
    passageTitle: passage.title,
    lessonId: lesson.id,
    lessonTitle: lesson.title,
    lessonDifficulty: lesson.difficulty,
    estimatedMinutes: lesson.estimatedMinutes,
    passed: passage.passed ?? false,
  }));

/** The passage with its lesson's words for the glossary. */
const loadPractice = async (practice: ReadingPractice, levelName: string): Promise<ReadingViewData> => {
  const [passage, vocabulary] = await Promise.all([
    getPassage(practice.passageId),
    getLessonVocabulary(practice.lessonId),
  ]);
  const words = Object.fromEntries(
    vocabulary.map((word) => [word.kanji ?? word.kana, {
      kana: word.kana,
      kanji: word.kanji,
      romaji: word.romaji,
      meaning: word.meaning,
    }]),
  );
  return {
    passage,
    lessonId: practice.lessonId,
    lessonTitle: practice.lessonTitle,
    difficulty: practice.lessonDifficulty ?? levelName,
    words,
  };
};

const errorText = (err: unknown, fallback: string) => (err instanceof Error ? err.message : fallback);

export const Reading = ({ onBack }: { onBack: () => void }) => {
  // Navigation & Mode states
  const [screen, setScreen] = useState<'lessons' | 'practice' | 'results'>('lessons');
  const [practices, setPractices] = useState<ReadingPractice[]>([]);
  const [isLoadingPractices, setIsLoadingPractices] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Practice States
  const [data, setData] = useState<ReadingViewData | null>(null);
  const [levelName, setLevelName] = useState('');
  const [showPopup, setShowPopup] = useState<string | null>(null);
  const [showTranslation, setShowTranslation] = useState<Record<number, boolean>>({});
  
  // Quiz answers: question id -> selected option id
  const [answers, setAnswers] = useState<Record<number, number>>({});

  // Graded by the server: score, per-question results and the words added to the review queue
  const [result, setResult] = useState<SubmitReadingAttemptData | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // List each passage at the learner's level as an individual practice.
  useEffect(() => {
    const fetchPractices = async () => {
      try {
        const level = await getActiveLevel();
        setLevelName(level.name);
        const lessons = await getLevelLessons(level.id);
        const list = lessons.flatMap(toReadingPractice);
        setPractices(list);
        setError(null);
        const requested = Number(new URLSearchParams(window.location.search).get(PASSAGE_PARAM));
        const target = list.find((practice) => practice.passageId === requested);
        if (target) {
          setData(await loadPractice(target, level.name));
          setScreen('practice');
        }
      } catch (err) {
        console.error('Failed to load reading practices:', err);
        setError(errorText(err, 'Unable to load reading practices.'));
      } finally {
        setIsLoadingPractices(false);
      }
    };
    void fetchPractices();
  }, []);

  const handleSelectPractice = async (practice: ReadingPractice) => {
    // Reset quiz state
    setAnswers({});
    setResult(null);
    setShowTranslation({});
    setError(null);

    try {
      setData(await loadPractice(practice, levelName));
      setScreen('practice');
    } catch (err) {
      console.error('Failed to load reading passage:', err);
      setError(errorText(err, 'Unable to load this reading passage.'));
    }
  };

  const answeredCount = data ? data.passage.questions.filter((question) => answers[question.id] !== undefined).length : 0;
  const allAnswered = !!data && answeredCount === data.passage.questions.length;

  const handleSelectOption = (questionId: number, optionId: number) => {
    setAnswers(prev => ({ ...prev, [questionId]: optionId }));
  };

  const handleSubmit = async () => {
    if (!data) return;
    setIsSubmitting(true);

    try {
      const attempt = await submitReadingAttempt({
        passageId: data.passage.id,
        answers: Object.entries(answers).map(([questionId, selectedOptionId]) => ({
          questionId: Number(questionId),
          selectedOptionId,
        })),
      });
      setResult(attempt);
      setScreen('results');
      if (attempt.passed) {
        const passageId = data.passage.id;
        setPractices((prev) => prev.map((item) => (item.passageId === passageId ? { ...item, passed: true } : item)));
      }
    } catch (err) {
      console.error('Failed to submit reading attempt:', err);
      setError(errorText(err, 'Unable to submit your reading attempt.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  // Helper to dynamically wrap vocab words in interactive hover spans
  const renderInteractiveText = (text: string) => {
    if (!data) return text;
    let parts: React.ReactNode[] = [text];

    Object.keys(data.words).forEach(word => {
      const newParts: React.ReactNode[] = [];
      parts.forEach((part, i) => {
        if (typeof part === 'string') {
          const split = part.split(word);
          split.forEach((s, j) => {
            newParts.push(s);
            if (j < split.length - 1) {
              newParts.push(
                <span key={`${word}-${i}-${j}`} className="relative inline-block mx-0.5">
                  <span
                    onMouseEnter={() => setShowPopup(word)}
                    onMouseLeave={() => setShowPopup(null)}
                    className="bg-primary/5 text-primary border-b-2 border-primary/20 border-dashed px-1 cursor-help hover:bg-primary/10 transition-all font-bold"
                  >
                    {word}
                  </span>
                  <AnimatePresence>
                    {showPopup === word && (
                      <motion.div
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, y: 10 }}
                        className="absolute bottom-full left-1/2 -translate-x-1/2 mb-4 w-56 bg-white rounded-2xl shadow-2xl border border-primary/10 p-5 z-20 pointer-events-none"
                      >
                        <div className="text-center border-b pb-3 mb-3">
                          <p className="text-xs font-bold text-muted-foreground tracking-widest mb-1">{data.words[word].kana}</p>
                          <p className="text-2xl font-black text-primary">{word}</p>
                        </div>
                        <div className="text-center space-y-1">
                          <p className="text-sm font-bold text-gray-700">{data.words[word].meaning}</p>
                          <p className="text-[10px] font-bold text-gray-400">{data.words[word].romaji}</p>
                        </div>
                        <div className="absolute top-full left-1/2 -translate-x-1/2 -mt-1 border-4 border-transparent border-t-white" />
                      </motion.div>
                    )}
                  </AnimatePresence>
                </span>
              );
            }
          });
        } else {
          newParts.push(part);
        }
      });
      parts = newParts;
    });

    return parts;
  };

  const upNextId = practices.find((practice) => !practice.passed)?.passageId;

  return (
    <div className="min-h-screen bg-[#f7f9fb] flex flex-col font-sans selection:bg-primary/10">
      
      {/* Header bar */}
      <div className="w-full bg-white border-b sticky top-0 z-10 shrink-0">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <button 
            onClick={() => {
              if (screen !== 'lessons') {
                setScreen('lessons');
              } else {
                onBack();
              }
            }} 
            className="w-10 h-10 flex items-center justify-center rounded-full hover:bg-gray-50 text-gray-500 transition-colors group"
          >
            <ChevronLeft className="w-5 h-5 group-hover:-translate-x-0.5 transition-transform" />
          </button>
          <div className="text-[10px] font-black uppercase tracking-widest text-muted-foreground flex items-center gap-2 bg-gray-50 px-3 py-1.5 rounded-full">
            <Book className="w-3 h-3 text-primary" />
            Reading Comprehension
          </div>
          <div className="w-10"></div>
        </div>
      </div>

      <AnimatePresence mode="wait">
        {/* SCREEN 1: LESSON SELECTION */}
        {screen === 'lessons' && (
          <motion.main 
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -15 }}
            className="flex-1 overflow-y-auto p-8 max-w-4xl mx-auto w-full space-y-8"
          >
            <div className="text-center space-y-3">
              <Badge className="bg-primary/10 text-primary border-primary/20 hover:bg-primary/20 font-bold uppercase tracking-widest">
                JLPT {levelName} Reading Foundation
              </Badge>
              <h2 className="text-4xl font-black text-primary tracking-tight">Japanese Reading Comprehension {levelName}</h2>
              <p className="text-muted-foreground max-w-lg mx-auto font-medium">
                Pick one of the cultural articles below to build your vocabulary through images and practice reading comprehension.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {practices.map((practice) => (
                <Card 
                  key={practice.passageId}
                  className="hover:shadow-xl hover:border-primary/40 transition-all duration-300 group cursor-pointer border-gray-100 rounded-3xl"
                  onClick={() => void handleSelectPractice(practice)}
                >
                  <CardContent className="p-6 flex flex-col justify-between h-full space-y-6">
                    <div className="flex justify-between items-start">
                      <div className="p-3 bg-secondary rounded-2xl group-hover:bg-primary group-hover:text-white transition-colors duration-300">
                        <BookOpen className="w-6 h-6 text-primary group-hover:text-white" />
                      </div>
                      <div className="flex items-center gap-2">
                        {practice.passed ? (
                          <Badge className="bg-emerald-50 text-emerald-600 border-none text-[10px] font-bold uppercase">Passed</Badge>
                        ) : practice.passageId === upNextId ? (
                          <Badge className="bg-accent text-white border-none text-[10px] font-bold uppercase">Up next</Badge>
                        ) : null}
                        <Badge variant="outline" className="text-[10px] font-bold text-muted-foreground uppercase border-gray-200">
                          {practice.estimatedMinutes ?? '—'} min
                        </Badge>
                      </div>
                    </div>

                    <div className="space-y-2">
                      {/* <span className="text-[10px] font-black uppercase text-accent tracking-[0.2em]">Lesson {lesson.lessonOrder}</span> */}
                      <h3 className="text-xl font-bold text-primary tracking-tight leading-snug group-hover:text-accent transition-colors">
                        {practice.passageTitle ?? practice.lessonTitle}
                      </h3>
                      <p className="text-xs font-medium text-muted-foreground">{practice.lessonTitle}</p>
                    </div>

                    <div className="flex items-center gap-2 text-xs font-bold text-primary group-hover:gap-3 transition-all pt-2">
                      Read the article
                      <ChevronRight className="w-4 h-4" />
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
            {isLoadingPractices && <p className="text-center text-sm font-medium text-muted-foreground">Loading reading practices...</p>}
            {!isLoadingPractices && practices.length === 0 && !error && (
              <p className="text-center text-sm font-medium text-muted-foreground">No reading passages are available yet.</p>
            )}
            {error && <p className="text-center text-sm font-bold text-destructive">{error}</p>}
          </motion.main>
        )}

        {/* SCREEN 2: PRACTICE */}
        {screen === 'practice' && data && (
          <motion.main 
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="flex-1 overflow-y-auto p-8 lg:p-12 no-scrollbar"
          >
            <div className="max-w-6xl mx-auto flex flex-col lg:flex-row gap-12 items-start">
              
              {/* Left Column: Reading Content & Questions */}
              <div className="flex-1 space-y-12 w-full">
                
                {/* Reading Passage Cards */}
                <article className="bg-white rounded-[40px] border border-gray-100 shadow-2xl p-8 md:p-12 relative overflow-hidden space-y-8">
                  <div className="absolute top-0 left-0 w-full h-2 bg-linear-to-r from-primary to-accent" />
                  
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <span className="px-2 py-1 bg-primary/10 text-primary text-[10px] font-black rounded uppercase tracking-widest">JLPT {data.difficulty}</span>
                      <span className="text-xs font-bold text-muted-foreground uppercase tracking-widest">Detailed Reading</span>
                    </div>
                  </div>

                  <h1 className="text-4xl font-jp text-primary font-black leading-tight border-b pb-6">
                    {data.passage.title ?? data.lessonTitle}
                  </h1>

                  {/* Keep the translation toggle per paragraph. */}
                  <div className="space-y-10">
                    {data.passage.contentJapanese.split('\n').map((paragraph, index) => {
                      const translation = data.passage.contentVietnamese?.split('\n')[index];
                      return (
                        <div key={`${index}-${paragraph}`} className="space-y-4">
                          <div className="text-2xl font-jp leading-[1.9] text-gray-800 whitespace-pre-wrap">
                            {renderInteractiveText(paragraph)}
                          </div>
                          {translation && (
                            <>
                              <div className="pt-2">
                                <Button
                                  variant="outline"
                                  size="sm"
                                  onClick={() => setShowTranslation((prev) => ({ ...prev, [index]: !prev[index] }))}
                                  className="text-primary text-[10px] font-bold uppercase tracking-widest gap-2 rounded-xl border-primary/20 hover:bg-primary/5"
                                >
                                  {showTranslation[index] ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                                  {showTranslation[index] ? 'Hide translation' : 'Show translation'}
                                </Button>
                              </div>
                              <AnimatePresence>
                                {showTranslation[index] && (
                                  <motion.div
                                    initial={{ opacity: 0, height: 0 }}
                                    animate={{ opacity: 1, height: 'auto' }}
                                    exit={{ opacity: 0, height: 0 }}
                                    className="p-5 bg-secondary/40 border border-primary/5 rounded-2xl text-sm text-gray-600 leading-relaxed font-medium mt-2"
                                  >
                                    {translation}
                                  </motion.div>
                                )}
                              </AnimatePresence>
                            </>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </article>

                {/* Comprehension Quiz Card */}
                <section className="bg-white rounded-[40px] border border-gray-100 shadow-2xl p-8 md:p-12 space-y-8">
                  <div className="space-y-2">
                    <h2 className="text-3xl font-black text-primary tracking-tight">Comprehension Check</h2>
                    <p className="text-sm font-bold text-muted-foreground uppercase tracking-widest italic">Answer the following questions based on the reading passage</p>
                  </div>

                  <div className="space-y-12 pt-6">
                    {data.passage.questions.map((q, i) => (
                      <div key={q.id} className="space-y-6">
                        <div className="text-lg font-jp font-bold text-gray-800 flex gap-4">
                          <span className="w-8 h-8 rounded-full bg-primary/5 text-primary flex items-center justify-center text-sm shrink-0 border border-primary/10">
                            {i + 1}
                          </span>
                          <div className="pt-0.5">{q.questionText}</div>
                        </div>
                        <div className="grid gap-3 pl-12" role="radiogroup" aria-label={`Question ${i + 1}`}>
                          {q.options.map((opt) => (
                            <button
                              key={opt.id}
                              role="radio"
                              aria-checked={answers[q.id] === opt.id}
                              onClick={() => handleSelectOption(q.id, opt.id)}
                              className={`text-left py-4 px-6 rounded-2xl border transition-all font-jp font-medium text-gray-600 group flex items-center justify-between ${
                                answers[q.id] === opt.id ? 'border-primary bg-primary/5 shadow-xs' : 'border-gray-100 hover:border-primary/50'
                              }`}
                            >
                              {opt.optionText}
                              {answers[q.id] === opt.id && <CheckCircle2 className="w-5 h-5 text-primary" />}
                            </button>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="pt-8 flex items-center justify-end gap-4">
                    <span className="text-xs font-bold text-muted-foreground">
                      {answeredCount} / {data.passage.questions.length} answered
                    </span>
                    <Button
                      onClick={handleSubmit}
                      disabled={isSubmitting || !allAnswered}
                      className="h-14 px-10 bg-accent hover:bg-accent/90 rounded-2xl font-black uppercase tracking-widest text-xs gap-3 shadow-xl shadow-accent/25"
                    >
                      {isSubmitting ? 'Evaluating...' : 'Submit and grade'}
                      <ChevronRight className="w-4 h-4" />
                    </Button>
                  </div>
                  {error && <p className="text-right text-sm font-bold text-destructive">{error}</p>}
                </section>
              </div>

              {/* Right Column: Vocabulary Panel */}
              <aside className="w-full lg:w-80 shrink-0 space-y-8">
                <div className="bg-white rounded-3xl border border-gray-100 shadow-xl p-8 sticky top-24">
                  <div className="flex items-center gap-3 mb-8 pb-4 border-b border-gray-50">
                    <Book className="w-5 h-5 text-primary" />
                    <h3 className="font-black text-primary tracking-tight">Vocabulary</h3>
                  </div>
                  <div className="space-y-6 max-h-[60vh] overflow-y-auto no-scrollbar pr-2">
                    {Object.entries(data.words).map(([kanji, details]) => (
                      <div key={kanji} className="group cursor-pointer">
                        <div className="flex justify-between items-start mb-1">
                          <span className="text-lg font-jp font-black text-gray-800 group-hover:text-primary transition-colors">{kanji}</span>
                        </div>
                        <p className="text-[10px] font-bold text-primary/40 uppercase tracking-widest">{details.kana}</p>
                        <p className="text-xs font-bold text-gray-500 mt-1">{details.meaning}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </aside>

            </div>
          </motion.main>
        )}

        {/* SCREEN 3: RESULTS SUMMARY */}
        {screen === 'results' && result && data && (
          <motion.main
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0 }}
            className="flex-1 overflow-y-auto p-8 max-w-2xl mx-auto w-full flex flex-col items-center py-16 space-y-8"
          >
            <div className="bg-white rounded-[40px] border border-gray-100 shadow-2xl p-12 text-center w-full space-y-8 relative overflow-hidden">
              <div className={`absolute top-0 left-0 w-full h-2 bg-linear-to-r ${result.passed ? 'from-emerald-500' : 'from-amber-400'} to-primary`} />

              <div
                className={`w-20 h-20 rounded-full flex items-center justify-center mx-auto shadow-xs border ${
                  result.passed ? 'bg-emerald-50 border-emerald-100' : 'bg-amber-50 border-amber-100'
                }`}
              >
                {result.passed ? <Trophy className="w-10 h-10 text-emerald-500" /> : <RotateCcw className="w-10 h-10 text-amber-500" />}
              </div>

              <div className="space-y-2">
                <Badge
                  className={`border-none font-bold uppercase text-[10px] tracking-widest px-3 py-1 ${
                    result.passed ? 'bg-emerald-50 text-emerald-600' : 'bg-amber-50 text-amber-600'
                  }`}
                >
                  {result.passed ? 'Passed' : 'Not passed yet'}
                </Badge>
                <h2 className="text-3xl font-black text-primary tracking-tight">{data.passage.title ?? data.lessonTitle}</h2>
                <p className="text-sm text-muted-foreground font-medium">
                  {result.passed
                    ? 'You understood the passage. Check your answers below, then move on.'
                    : 'You need 70% to pass. Check the answers below and read the passage again.'}
                </p>
              </div>

              {/* Central circular score graph */}
              <div className="flex justify-center py-4">
                <div className="relative w-40 h-40 flex items-center justify-center">
                  <svg className="w-full h-full absolute inset-0 transform -rotate-90" viewBox="0 0 100 100">
                    <circle cx="50" cy="50" r="45" fill="none" stroke="#E2E8F0" strokeWidth="6" />
                    <motion.circle
                      cx="50"
                      cy="50"
                      r="45"
                      fill="none"
                      stroke={result.passed ? '#10b981' : '#f59e0b'}
                      strokeWidth="6"
                      strokeLinecap="round"
                      initial={{ strokeDasharray: '282.7', strokeDashoffset: '282.7' }}
                      animate={{ strokeDashoffset: 282.7 - (282.7 * result.score) / 100 }}
                      transition={{ duration: 1.2, ease: 'easeOut' }}
                    />
                  </svg>
                  <div className="flex flex-col items-center justify-center">
                    <span className={`text-5xl font-black ${result.passed ? 'text-emerald-500' : 'text-amber-500'}`}>
                      {Math.round(result.score)}%
                    </span>
                    <span className="text-[9px] font-black uppercase tracking-widest text-muted-foreground mt-1">
                      {result.results.filter((item) => item.correct).length} / {result.results.length} correct
                    </span>
                  </div>
                </div>
              </div>

              {result.xpEarned > 0 && (
                <div className="p-5 bg-[#f8fafc] rounded-2xl border flex justify-between items-center max-w-sm mx-auto">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 bg-emerald-500 rounded-xl flex items-center justify-center text-white shadow-md">
                      <CheckCircle2 className="w-5 h-5" />
                    </div>
                    <p className="text-xs font-bold text-primary">Reading XP</p>
                  </div>
                  <span className="bg-emerald-500 text-white font-black text-xs px-3 py-1 rounded-lg">+{result.xpEarned} XP</span>
                </div>
              )}

              <div className="pt-4 flex flex-col gap-3">
                {!result.passed && (
                  <Button
                    onClick={() => {
                      setAnswers({});
                      setResult(null);
                      setScreen('practice');
                    }}
                    className="w-full h-12 bg-accent hover:bg-accent/90 font-bold uppercase text-[10px] tracking-widest rounded-xl gap-2"
                  >
                    <RotateCcw className="w-4 h-4" /> Read again and retry
                  </Button>
                )}
                <Button
                  onClick={() => setScreen('lessons')}
                  className="w-full h-12 bg-primary hover:bg-primary/95 font-bold uppercase text-[10px] tracking-widest rounded-xl transition-all"
                >
                  Other passages
                </Button>
                <Button
                  onClick={onBack}
                  variant="outline"
                  className="w-full h-12 border-2 text-muted-foreground font-bold uppercase text-[10px] tracking-widest rounded-xl hover:bg-gray-50"
                >
                  Return to Dashboard
                </Button>
              </div>
            </div>

            {result.newWords.length > 0 && (
              <section className="bg-white rounded-3xl border border-gray-100 shadow-xl p-8 w-full space-y-5">
                <div className="flex items-center justify-between gap-4">
                  <div className="flex items-center gap-3">
                    <Library className="w-5 h-5 text-primary" />
                    <h3 className="font-black text-primary tracking-tight">
                      {result.newWords.length} new {result.newWords.length === 1 ? 'word' : 'words'} added to your reviews
                    </h3>
                  </div>
                  <Link href="/dashboard/vocabulary" className="text-xs font-bold text-accent hover:underline shrink-0">
                    Review now
                  </Link>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  {result.newWords.map((word) => (
                    <div key={word.id} className="rounded-2xl border border-gray-100 p-4">
                      <p className="text-lg font-jp font-black text-gray-800">{word.kanji ?? word.kana}</p>
                      {word.kanji && <p className="text-[10px] font-bold text-primary/40 tracking-widest">{word.kana}</p>}
                      <p className="text-xs font-bold text-gray-500 mt-1">{word.meaning}</p>
                    </div>
                  ))}
                </div>
              </section>
            )}

            <section className="bg-white rounded-3xl border border-gray-100 shadow-xl p-8 w-full space-y-6">
              <h3 className="font-black text-primary tracking-tight">Your answers</h3>
              {data.passage.questions.map((question, index) => {
                const graded = result.results.find((item) => item.questionId === question.id);
                const optionText = (id: number | null | undefined) =>
                  question.options.find((option) => option.id === id)?.optionText;
                const correctText = optionText(graded?.correctOptionId);
                return (
                  <div key={question.id} className="space-y-2 border-t border-gray-50 pt-4 first:border-t-0 first:pt-0">
                    <p className="font-jp font-bold text-gray-800 flex gap-2">
                      {graded?.correct ? (
                        <CheckCircle2 className="w-5 h-5 text-emerald-500 shrink-0 mt-0.5" />
                      ) : (
                        <XCircle className="w-5 h-5 text-red-500 shrink-0 mt-0.5" />
                      )}
                      <span>
                        {index + 1}. {question.questionText}
                      </span>
                    </p>
                    <p className="pl-7 text-sm font-jp text-gray-600">
                      Your answer:{' '}
                      <span className={graded?.correct ? 'font-bold text-emerald-600' : 'font-bold text-red-500'}>
                        {optionText(graded?.selectedOptionId) ?? '—'}
                      </span>
                    </p>
                    {!graded?.correct && correctText && (
                      <p className="pl-7 text-sm font-jp text-gray-600">
                        Correct answer: <span className="font-bold text-emerald-600">{correctText}</span>
                      </p>
                    )}
                  </div>
                );
              })}
            </section>
          </motion.main>
        )}
      </AnimatePresence>
    </div>
  );
};
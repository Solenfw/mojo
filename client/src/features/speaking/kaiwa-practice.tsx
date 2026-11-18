import { useState, useRef, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  Mic,
  MicOff,
  Volume2,
  Bot,
  X,
  Lightbulb,
  BookOpen,
  Award,
  ChevronRight,
  Sparkles,
  CheckCircle,
  ArrowRight,
  SkipForward,
  AlertTriangle,
} from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent } from '@/components/ui/card';
import { getLevelLessons } from '@/features/curriculum/api';
import { getActiveLevel } from '@/features/curriculum/use-level';
import type {
  DialogueExchangeRead,
  DialogueRead,
  SubmitDialogueAttemptData,
  SubmitDialogueAttemptRequest,
} from '@/types/api.generated';
import { getDialogue, ratePronunciation, submitDialogueAttempt } from './api';
import { getJapaneseVoice, speakJapanese, stopSpeech, unlockSpeech } from './tts';

interface PracticeLesson {
  id: number;
  dialogueId: number;
  title: string;
  lessonTitle: string;
  estimatedMinutes: number | null;
  passed: boolean;
}

interface ChatMessage {
  id: string;
  speaker: string;
  role: 'assistant' | 'user';
  japanese: string;
  romaji?: string;
  english?: string;
  userTranscript?: string;
  score?: number;
  feedback?: string;
  skipped?: boolean;
}

interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onstart: (() => void) | null;
  onresult: ((event: { results: { 0: { 0: { transcript: string } } } }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void; // stops without delivering a result
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionLike;

const speechRecognition = (): SpeechRecognitionConstructor | undefined => {
  if (typeof window === 'undefined') return undefined;
  const speechWindow = window as Window & {
    SpeechRecognition?: SpeechRecognitionConstructor;
    webkitSpeechRecognition?: SpeechRecognitionConstructor;
  };
  return speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
};

/** What to tell the learner for a recognition error; null when there's nothing to say (e.g. they stopped it). */
const recognitionErrorText = (error: string): string | null => {
  switch (error) {
    case 'aborted':
      return null;
    case 'no-speech':
      return "Didn't hear anything. Tap the microphone and say the line.";
    case 'audio-capture':
      return 'No microphone was found. Connect one, or skip this line.';
    case 'network':
      return "Speech recognition couldn't reach its service. Check your connection, or skip this line.";
    default:
      return `Speech recognition stopped (${error}). Try again, or skip this line.`;
  }
};

const errorText = (err: unknown, fallback: string) => (err instanceof Error ? err.message : fallback);

export const KaiwaPractice = ({ onBack }: { onBack: () => void }) => {
  // Navigation & Mode states
  const [screen, setScreen] = useState<'lessons' | 'dialogue-practice' | 'results'>('lessons');
  const [lessons, setLessons] = useState<PracticeLesson[]>([]);
  const [levelName, setLevelName] = useState('');
  const [selectedLesson, setSelectedLesson] = useState<PracticeLesson | null>(null);
  const [dialogue, setDialogue] = useState<DialogueRead | null>(null);

  // Practice Flow states
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>([]);
  const [currentLineIndex, setCurrentLineIndex] = useState(0);
  const [appRole, setAppRole] = useState<string>('');
  const [result, setResult] = useState<SubmitDialogueAttemptData | null>(null);
  const [error, setError] = useState<string | null>(null);
  
  // Microphone & Speech States
  const [isRecording, setIsRecording] = useState(false);
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  // Read once in the browser; the practice screen that uses it never renders on the server.
  const [speechSupported] = useState(() => speechRecognition() !== undefined);
  const [micDenied, setMicDenied] = useState(false);
  const [micNotice, setMicNotice] = useState<string | null>(null);
  const [hasJapaneseVoice, setHasJapaneseVoice] = useState(true);

  // Feedback states
  const [currentTurnFeedback, setCurrentTurnFeedback] = useState<{
    score: number;
    feedback: string;
    isCorrect: boolean;
  } | null>(null);

  const scrollRef = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const turnsRef = useRef<SubmitDialogueAttemptRequest['turns']>([]);

  // Fetch every lesson at the learner's level that contains at least one dialogue.
  useEffect(() => {
    const fetchLessons = async () => {
      try {
        const level = await getActiveLevel();
        setLevelName(level.name);
        const curriculum = await getLevelLessons(level.id);
        setLessons(curriculum.flatMap((lesson) => lesson.dialogues.map((dialogueRef) => ({
          id: dialogueRef.id,
          dialogueId: dialogueRef.id,
          title: dialogueRef.title ?? lesson.title,
          lessonTitle: lesson.title,
          estimatedMinutes: lesson.estimatedMinutes,
          passed: dialogueRef.passed ?? false,
        }))));
        setError(null);
      } catch (err) {
        console.error('Failed to load speaking lessons:', err);
        setError(errorText(err, 'Unable to load speaking lessons.'));
      }
    };
    void fetchLessons();
  }, []);

  // Auto-scroll chat history
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [chatHistory]);

  // Check once for a Japanese voice so the user can be told why the partner is silent; stop speaking on leave.
  useEffect(() => {
    void getJapaneseVoice().then((voice) => setHasJapaneseVoice(voice !== null));
    return stopSpeech;
  }, []);

  const handleSelectLesson = async (lesson: PracticeLesson) => {
    unlockSpeech(); // still inside the click, so Safari allows the first line to be spoken later
    setSelectedLesson(lesson);
    setError(null);
    try {
      const loadedDialogue = await getDialogue(lesson.dialogueId);
      const exchanges = [...loadedDialogue.exchanges].sort((a, b) => a.orderIndex - b.orderIndex);
      const orderedDialogue = { ...loadedDialogue, exchanges };
      setDialogue(orderedDialogue);
      setScreen('dialogue-practice');

      // Setup state for the new dialogue and its server-submitted transcripts.
      setChatHistory([]);
      turnsRef.current = [];
      setResult(null);
      setCurrentLineIndex(0);
      setCurrentTurnFeedback(null);

      // The first speaker is the App (Assistant); other speakers are played by the user.
      const firstSpeaker = exchanges[0]?.speaker || 'A';
      setAppRole(firstSpeaker);

      setTimeout(() => {
        void runConversationTurn(0, exchanges, firstSpeaker, loadedDialogue.id);
      }, 500);
    } catch (err) {
      console.error('Failed to load dialogue details:', err);
      setError(errorText(err, 'Unable to load this dialogue.'));
    }
  };

  const finishDialogue = async (dialogueId: number) => {
    setIsSubmitting(true);
    setError(null);
    try {
      const attempt = await submitDialogueAttempt({ dialogueId, turns: turnsRef.current });
      setResult(attempt);
      if (attempt.passed) {
        setLessons((prev) => prev.map((item) => (item.dialogueId === dialogueId ? { ...item, passed: true } : item)));
      }
      setScreen('results');
    } catch (err) {
      console.error('Failed to submit dialogue attempt:', err);
      setError(errorText(err, 'Unable to submit your dialogue attempt.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const runConversationTurn = (
    index: number,
    exchanges: DialogueExchangeRead[],
    botRole: string,
    dialogueId: number,
  ) => {
    if (index >= exchanges.length) {
      void finishDialogue(dialogueId);
      return;
    }

    const currentLine = exchanges[index];
    
    if (currentLine.speaker === botRole) {
      // App (Bot) Turn
      const newMsg: ChatMessage = {
        id: `bot-${currentLine.id}`,
        speaker: currentLine.speaker,
        role: 'assistant',
        japanese: currentLine.jaText,
        romaji: currentLine.jaRomaji,
        english: currentLine.enText,
      };

      setChatHistory(prev => [...prev, newMsg]);

      // Advance shortly after the line has been spoken; the timer covers browsers that never report the end.
      let advanced = false;
      const advance = () => {
        if (advanced) return;
        advanced = true;
        setCurrentLineIndex(index + 1);
        runConversationTurn(index + 1, exchanges, botRole, dialogueId);
      };
      void speakJapanese(currentLine.jaText, () => setTimeout(advance, 600));
      setTimeout(advance, Math.max(3500, currentLine.jaText.length * 300 + 2000));
    } else {
      // User Turn: Wait for user interaction
      setCurrentLineIndex(index);
      setCurrentTurnFeedback(null);
      setMicNotice(null);
    }
  };

  const toggleRecording = () => {
    if (isRecording) {
      recognitionRef.current?.stop();
    } else {
      try {
        recognitionRef.current?.start();
      } catch (err) {
        console.error('Recognition start failed', err);
        setIsRecording(false);
        setMicNotice("The microphone couldn't start. Try again, or skip this line.");
      }
    }
  };

  const simulateUserSpeech = () => {
    if (!dialogue) return;
    const currentLine = dialogue.exchanges[currentLineIndex];
    // Simply submit expected Japanese as transcribed output
    void evaluateUserSpeech(currentLine.jaText);
  };

  /** Move past a line the learner can't say right now. It's sent without a transcript, so it scores 0. */
  const skipLine = () => {
    if (!dialogue) return;
    const currentLine = dialogue.exchanges[currentLineIndex];
    if (!currentLine) return;
    recognitionRef.current?.abort();
    turnsRef.current = turnsRef.current.filter((turn) => turn.exchangeId !== currentLine.id);
    setChatHistory((prev) => [
      ...prev,
      { id: `user-${currentLine.id}`, speaker: currentLine.speaker, role: 'user', japanese: currentLine.jaText, skipped: true },
    ]);
    handleNextLine();
  };

  const evaluateUserSpeech = useCallback(async (spokenText: string) => {
    if (!dialogue) return;
    const currentLine = dialogue.exchanges[currentLineIndex];
    if (!currentLine) return;
    setIsEvaluating(true);
    setError(null);

    try {
      const rating = await ratePronunciation({
        expectedText: currentLine.jaText,
        userTranscript: spokenText,
        romaji: currentLine.jaRomaji,
      });
      setCurrentTurnFeedback({
        score: rating.score,
        feedback: rating.feedback,
        isCorrect: rating.isCorrect,
      });
      turnsRef.current = [
        ...turnsRef.current.filter((turn) => turn.exchangeId !== currentLine.id),
        { exchangeId: currentLine.id, transcript: spokenText },
      ];

      const userMsg: ChatMessage = {
        id: `user-${currentLine.id}`,
        speaker: currentLine.speaker,
        role: 'user',
        japanese: currentLine.jaText,
        userTranscript: spokenText,
        score: rating.score,
        feedback: rating.feedback,
      };
      setChatHistory((prev) => [...prev, userMsg]);
    } catch (err) {
      console.error('Error rating pronunciation:', err);
      setError(errorText(err, 'Unable to rate this pronunciation.'));
    } finally {
      setIsEvaluating(false);
    }
  }, [dialogue, currentLineIndex]);

  // Initialize Speech Recognition after its callback is available.
  useEffect(() => {
    const SpeechRecognition = speechRecognition();
    if (!SpeechRecognition) return;

    const recognition = new SpeechRecognition();
    recognition.lang = 'ja-JP';
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.onstart = () => {
      setIsRecording(true);
      setMicNotice(null);
    };
    recognition.onresult = (event) => void evaluateUserSpeech(event.results[0][0].transcript);
    recognition.onerror = (event) => {
      console.error('Speech recognition error:', event.error);
      setIsRecording(false);
      if (event.error === 'not-allowed' || event.error === 'service-not-allowed') setMicDenied(true);
      else setMicNotice(recognitionErrorText(event.error));
    };
    recognition.onend = () => setIsRecording(false);
    recognitionRef.current = recognition;

    return () => {
      recognition.onstart = null;
      recognition.onresult = null;
      recognition.onerror = null;
      recognition.onend = null;
      recognitionRef.current = null;
    };
  }, [evaluateUserSpeech]);

  const handleNextLine = () => {
    if (!dialogue) return;
    const nextIndex = currentLineIndex + 1;
    setCurrentTurnFeedback(null);
    setCurrentLineIndex(nextIndex);
    void runConversationTurn(nextIndex, dialogue.exchanges, appRole, dialogue.id);
  };

  const handleRepeatLine = (text: string) => {
    void speakJapanese(text);
  };

  const upNextId = lessons.find((lesson) => !lesson.passed)?.id;

  return (
    <div className="fixed inset-0 h-screen bg-[#f7f9fb] flex flex-col font-sans z-100">
      {/* Header */}
      <header className="bg-white border-b border-gray-200 flex justify-between items-center px-6 h-16 w-full shrink-0 shadow-xs">
        <div className="flex items-center gap-4">
          <button 
            onClick={() => {
              if (screen !== 'lessons') {
                setScreen('lessons');
              } else {
                onBack();
              }
            }} 
            className="text-gray-500 hover:text-primary transition-colors p-2 rounded-full hover:bg-gray-100"
          >
            <X className="w-5 h-5" />
          </button>
          <div className="h-6 w-px bg-gray-200 mx-2"></div>
          <h1 className="text-lg font-bold text-primary tracking-tight">Mojo</h1>
          <Badge className="bg-accent/15 text-accent border-none font-bold text-[10px] tracking-widest px-3 py-1 uppercase">
            Kaiwa Partner
          </Badge>
        </div>
      </header>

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
                JLPT {levelName} Speaking Path
              </Badge>
              <h2 className="text-4xl font-black text-primary tracking-tight">Practicing Conversational Japanese dialogues with AI</h2>
              <p className="text-muted-foreground max-w-lg mx-auto font-medium">
                Choose a real-world conversational scenario below to start practicing your speaking skills with our AI assistant.
              </p>
              </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {lessons.map((lesson) => (
                <Card 
                  key={lesson.id}
                  className="hover:shadow-xl hover:border-primary/40 transition-all duration-300 group cursor-pointer border-gray-100 rounded-3xl"
                  onClick={() => void handleSelectLesson(lesson)}
                >
                  <CardContent className="p-6 flex flex-col justify-between h-full space-y-6">
                    <div className="flex justify-between items-start">
                      <div className="p-3 bg-secondary rounded-2xl group-hover:bg-primary group-hover:text-white transition-colors duration-300">
                        <BookOpen className="w-6 h-6 text-primary group-hover:text-white" />
                      </div>
                      <div className="flex items-center gap-2">
                        {lesson.passed ? (
                          <Badge className="bg-emerald-50 text-emerald-600 border-none text-[10px] font-bold uppercase">Passed</Badge>
                        ) : lesson.id === upNextId ? (
                          <Badge className="bg-accent text-white border-none text-[10px] font-bold uppercase">Up next</Badge>
                        ) : null}
                        <Badge variant="outline" className="text-[10px] font-bold text-muted-foreground uppercase border-gray-200">
                          {lesson.estimatedMinutes ?? '—'} min
                        </Badge>
                      </div>
                    </div>

                    <div className="space-y-2">
                      <h3 className="text-xl font-bold text-primary tracking-tight leading-snug group-hover:text-accent transition-colors">
                        {lesson.title}
                      </h3>
                      <p className="text-xs font-medium text-muted-foreground">{lesson.lessonTitle}</p>
                    </div>

                    <div className="flex items-center gap-2 text-xs font-bold text-primary group-hover:gap-3 transition-all pt-2">
                      Start the dialogue
                      <ChevronRight className="w-4 h-4" />
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </motion.main>
        )}

        {/* SCREEN 2: ACTIVE PRACTICE FLOW */}
        {screen === 'dialogue-practice' && dialogue && (
          <motion.main 
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="flex-1 flex flex-col lg:flex-row w-full overflow-hidden"
          >
            {/* Left Panel: Conversation log */}
            <div className="flex-1 flex flex-col bg-white border-r border-gray-100 relative h-full">
              <div className="p-6 border-b border-gray-50 flex justify-between items-center bg-gray-50/50 shrink-0">
                <div>
                  <h2 className="text-xl font-black text-primary tracking-tight">{selectedLesson?.lessonTitle}</h2>
                  <p className="text-[10px] font-black text-muted-foreground uppercase tracking-widest">{dialogue.title}</p>
                </div>
                <Badge className="bg-emerald-50 text-emerald-600 border border-emerald-100 font-bold uppercase text-[9px]">
                  Auto-play Pronunciation
                </Badge>
              </div>
              {!hasJapaneseVoice && (
                <div className="px-6 py-3 bg-amber-50 border-b border-amber-100 text-xs text-amber-800 shrink-0">
                  <span className="font-bold">No Japanese voice found in this browser, so lines can&apos;t be read aloud.</span>{' '}
                  Use Chrome, or on macOS add one in System Settings → Accessibility → Spoken Content → System Voice →
                  Manage Voices → Japanese, then reload.
                </div>
              )}

              {/* Chat View */}
              <div className="flex-1 overflow-y-auto p-6 space-y-6 pb-24 no-scrollbar" ref={scrollRef}>
                {chatHistory.map((msg) => (
                  <motion.div
                    key={msg.id}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className={`flex gap-4 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    {msg.role === 'assistant' && (
                      <div className="w-8 h-8 rounded-full bg-secondary flex items-center justify-center shrink-0 border shadow-xs">
                        <Bot className="w-4 h-4 text-primary" />
                      </div>
                    )}
                    <div className={`max-w-xl rounded-2xl p-5 border transition-all ${
                      msg.role === 'assistant'
                        ? 'bg-gray-50 border-gray-100'
                        : 'bg-indigo-50/50 border-indigo-100 shadow-xs'
                    }`}>
                      <div className="flex items-center justify-between gap-12 mb-2">
                        <span className="text-[9px] font-black uppercase tracking-widest text-primary/60">
                          {msg.speaker}
                        </span>
                        {msg.role === 'user' && msg.score !== undefined && (
                          <Badge className="bg-accent text-white border-none font-black text-[9px]">
                            {msg.score}/100 points
                          </Badge>
                        )}
                        {msg.skipped && (
                          <Badge className="bg-gray-200 text-gray-600 border-none font-black text-[9px]">Skipped · 0 points</Badge>
                        )}
                        {msg.role === 'assistant' && (
                          <button 
                            onClick={() => handleRepeatLine(msg.japanese)} 
                            className="p-1 hover:bg-gray-200/50 rounded-full text-primary transition-colors"
                          >
                            <Volume2 className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </div>
                      <p className="text-2xl font-jp mb-2 text-primary leading-tight font-medium">
                        {msg.japanese}
                      </p>
                      {msg.role === 'user' && msg.userTranscript && (
                        <div className="mt-2 text-xs border-t border-indigo-100/50 pt-2 space-y-1">
                          <p className="font-bold text-indigo-900/60">Speech Recognized:</p>
                          <p className="font-jp text-indigo-900 italic">&quot;{msg.userTranscript}&quot;</p>
                        </div>
                      )}
                      {msg.romaji && <p className="text-xs text-primary/60 italic font-medium">{msg.romaji}</p>}
                      {msg.english && <p className="text-xs text-muted-foreground mt-2 border-t pt-2 border-gray-100">{msg.english}</p>}
                    </div>
                  </motion.div>
                ))}
                
                {isEvaluating && (
                  <div className="flex justify-end gap-4 animate-pulse">
                    <div className="max-w-xl flex-1 bg-gray-50 border rounded-2xl h-24" />
                  </div>
                )}
              </div>
            </div>

            {/* Right Panel: Active Action Card */}
            <div className="w-full lg:w-112.5 bg-[#f8fafc] border-t lg:border-t-0 flex flex-col shrink-0 justify-between">
              
              {/* Top: Current Prompt Display */}
              <div className="p-8 space-y-6 flex-1 overflow-y-auto no-scrollbar">
                <div className="space-y-2 text-center lg:text-left">
                  <span className="text-[10px] font-black uppercase text-accent tracking-[0.25em]">It&apos;s your turn to speak</span>
                  <h3 className="text-xs font-bold text-muted-foreground uppercase tracking-widest">
                    Turn {currentLineIndex + 1} of {dialogue.exchanges.length}
                  </h3>
                </div>

                {dialogue.exchanges[currentLineIndex] && (
                  <Card className="border-none shadow-lg rounded-3xl overflow-hidden bg-white">
                    <CardContent className="p-8 space-y-6">
                      <div className="space-y-2 text-center">
                        <span className="text-[9px] font-black uppercase text-primary/40 tracking-wider">Correct Speaking Example:</span>
                        <h4 className="text-3xl font-jp font-black text-primary leading-snug">
                          {dialogue.exchanges[currentLineIndex].jaText}
                        </h4>
                        <p className="text-sm font-medium text-primary/70 italic">
                          {dialogue.exchanges[currentLineIndex].jaRomaji}
                        </p>
                      </div>

                      <div className="p-4 bg-secondary/30 rounded-2xl text-center border">
                        <span className="text-[9px] font-black uppercase text-primary/40 tracking-wider block mb-1">English Meaning:</span>
                        <p className="text-xs text-primary font-bold">
                          {dialogue.exchanges[currentLineIndex].enText}
                        </p>
                      </div>

                      <div className="flex justify-center">
                        <Button 
                          variant="ghost" 
                          size="sm" 
                          onClick={() => handleRepeatLine(dialogue.exchanges[currentLineIndex].jaText)}
                          className="text-primary hover:bg-secondary text-[10px] font-bold uppercase tracking-widest gap-2"
                        >
                          <Volume2 className="w-4 h-4" />
                          Auto-play Pronunciation
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                )}

                {/* Pronunciation Feedback Panel */}
                <AnimatePresence mode="wait">
                  {currentTurnFeedback && (
                    <motion.div
                      initial={{ opacity: 0, y: 15 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="bg-white rounded-3xl p-6 border shadow-lg space-y-4"
                    >
                      <div className="flex items-center justify-between border-b pb-4">
                        <div className="flex items-center gap-2">
                          <Award className="w-5 h-5 text-accent" />
                          <span className="text-xs font-black uppercase tracking-wider text-primary">Pronunciation Score</span>
                        </div>
                        <span className="text-3xl font-black text-accent">{currentTurnFeedback.score}/100</span>
                      </div>
                      
                      <div className="flex gap-3">
                        <div className="p-2 bg-emerald-50 rounded-xl shrink-0">
                          <Lightbulb className="w-5 h-5 text-emerald-500" />
                        </div>
                        <div className="space-y-1">
                          <span className="text-[10px] font-black uppercase tracking-widest text-emerald-600">Feedback from Sensei</span>
                          <p className="text-xs font-semibold text-gray-700 leading-relaxed">
                            {currentTurnFeedback.feedback}
                          </p>
                        </div>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>

              {/* Bottom: Interactive Recording and Controls */}
              <div className="p-8 bg-white border-t border-gray-100 flex flex-col gap-6">
                
                {(!speechSupported || micDenied) && !currentTurnFeedback && (
                  <div className="flex gap-3 rounded-2xl border border-amber-100 bg-amber-50 p-4 text-xs text-amber-800">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                    <p>
                      {!speechSupported ? (
                        <>
                          <span className="font-bold">This browser can&apos;t recognise speech.</span> Kaiwa works in Chrome,
                          Edge and Safari.
                        </>
                      ) : (
                        <>
                          <span className="font-bold">Microphone access is blocked.</span> Allow it in the site settings
                          next to the address bar, then reload the page.
                        </>
                      )}{' '}
                      You can skip lines meanwhile, but a skipped line scores 0.
                    </p>
                  </div>
                )}

                <div className="flex items-center justify-center gap-6 w-full">
                  {process.env.NODE_ENV !== 'production' && (
                    <button
                      onClick={simulateUserSpeech}
                      className="flex flex-col items-center gap-1.5 group outline-none"
                      title="Simulate Accurate Pronunciation"
                    >
                      <div className="w-10 h-10 rounded-full border border-gray-200 group-hover:bg-primary/5 group-hover:border-primary flex items-center justify-center transition-all bg-white shadow-xs">
                        <Sparkles className="w-4 h-4 text-gray-400 group-hover:text-primary" />
                      </div>
                      <span className="text-[8px] font-black uppercase tracking-widest text-muted-foreground group-hover:text-primary">Simulate</span>
                    </button>
                  )}

                  {/* Main Record Trigger */}
                  {currentTurnFeedback ? (
                    // Proceed to the next dialogue segment
                    <Button 
                      onClick={handleNextLine}
                      className="w-20 h-20 rounded-full bg-accent hover:bg-accent/90 shadow-xl shadow-accent/25 flex items-center justify-center border-4 border-white transition-all group"
                    >
                      <ArrowRight className="w-8 h-8 text-white group-hover:translate-x-0.5 transition-transform" />
                    </Button>
                  ) : (
                    // Capture User audio
                    <button
                      onClick={toggleRecording}
                      disabled={isEvaluating || isSubmitting || !speechSupported || micDenied}
                      aria-label={isRecording ? 'Stop recording' : 'Start recording'}
                      className="relative outline-none disabled:opacity-40 disabled:cursor-not-allowed"
                    >
                      <div className={`absolute inset-0 bg-accent transition-all duration-500 rounded-full ${isRecording ? 'opacity-20 scale-150 animate-ping' : 'opacity-0 scale-110'}`} />
                      <div className={`w-20 h-20 rounded-full flex items-center justify-center shadow-xl relative z-10 border-4 border-white transition-all ${
                        isRecording ? 'bg-red-600 scale-105' : 'bg-accent hover:bg-accent/90'
                      }`}>
                        {isRecording ? (
                          <MicOff className="w-8 h-8 text-white animate-pulse" />
                        ) : (
                          <Mic className="w-8 h-8 text-white" />
                        )}
                      </div>
                    </button>
                  )}

                  {/* Skip a line the learner can't say right now */}
                  {!currentTurnFeedback && (
                    <button
                      onClick={skipLine}
                      disabled={isEvaluating || isSubmitting}
                      className="flex flex-col items-center gap-1.5 group outline-none disabled:opacity-40"
                      title="Can't speak right now? Skip this line (it scores 0)"
                    >
                      <div className="w-10 h-10 rounded-full border border-gray-200 text-gray-400 group-hover:text-primary group-hover:border-primary flex items-center justify-center transition-all bg-white shadow-xs">
                        <SkipForward className="w-4 h-4" />
                      </div>
                      <span className="text-[8px] font-black uppercase tracking-widest text-muted-foreground group-hover:text-primary">Skip line</span>
                    </button>
                  )}
                </div>

                <div className="text-center">
                  {error && <p className="text-xs font-bold text-destructive mb-2">{error}</p>}
                  {micNotice && <p className="text-xs font-bold text-amber-700 mb-2">{micNotice}</p>}
                  <p className="text-[10px] font-black text-muted-foreground uppercase tracking-wider">
                    {isSubmitting
                      ? 'Submitting your dialogue for final scoring...'
                      : currentTurnFeedback 
                      ? 'Press the arrow to go to the next line'
                      : isRecording
                        ? 'Recording... Say the line above into the microphone'
                        : !speechSupported || micDenied
                          ? 'Speaking is unavailable, so lines can only be skipped'
                          : 'Press the microphone to start recording'}
                  </p>
                </div>
              </div>
            </div>
          </motion.main>
        )}

        {/* SCREEN 3: RESULTS SUMMARY */}
        {screen === 'results' && result && (
          <motion.main 
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0 }}
            className="flex-1 overflow-y-auto p-8 max-w-xl mx-auto w-full flex flex-col justify-center items-center py-16"
          >
            <div className="bg-white rounded-[40px] border border-gray-100 shadow-2xl p-12 text-center w-full space-y-8 relative overflow-hidden">
              <div className={`absolute top-0 left-0 w-full h-2 bg-linear-to-r ${result.passed ? 'from-emerald-500' : 'from-amber-400'} to-primary`} />

              <div
                className={`w-20 h-20 rounded-full flex items-center justify-center mx-auto shadow-xs border ${
                  result.passed ? 'bg-emerald-50 border-emerald-100' : 'bg-amber-50 border-amber-100'
                }`}
              >
                {result.passed ? (
                  <CheckCircle className="w-10 h-10 text-emerald-500" />
                ) : (
                  <AlertTriangle className="w-10 h-10 text-amber-500" />
                )}
              </div>

              <div className="space-y-2">
                <Badge
                  className={`border-none font-bold uppercase text-[10px] tracking-widest px-3 py-1 ${
                    result.passed ? 'bg-emerald-50 text-emerald-600' : 'bg-amber-50 text-amber-600'
                  }`}
                >
                  {result.passed ? 'Passed' : 'Not passed yet'}
                </Badge>
                <h2 className="text-3xl font-black text-primary tracking-tight">{dialogue?.title ?? 'Conversation'}</h2>
                {!result.passed && (
                  <p className="text-sm font-bold text-amber-700">You need 70 to pass. Skipped lines count as 0.</p>
                )}
                <p className="text-sm text-muted-foreground font-medium whitespace-pre-line text-left">{result.aiFeedback}</p>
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
                      initial={{ strokeDasharray: "282.7", strokeDashoffset: "282.7" }}
                      animate={{ strokeDashoffset: (282.7 - (282.7 * result.aiScore) / 100) }}
                      transition={{ duration: 1.2, ease: "easeOut" }}
                    />
                  </svg>
                  <div className="flex flex-col items-center justify-center">
                    <span className={`text-5xl font-black ${result.passed ? 'text-emerald-500' : 'text-amber-500'}`}>{Math.round(result.aiScore)}</span>
                    <span className="text-[9px] font-black uppercase tracking-widest text-muted-foreground mt-1">AI SCORE</span>
                  </div>
                </div>
              </div>

              {/* Awarded XP Summary Card */}
              <div className="p-5 bg-[#f8fafc] rounded-2xl border flex justify-between items-center max-w-sm mx-auto">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 bg-emerald-500 rounded-xl flex items-center justify-center text-white shadow-md">
                    <Award className="w-5 h-5" />
                  </div>
                  <div className="text-left">
                    <p className="text-xs font-bold text-primary">Awarded Practice Points</p>
                    <p className="text-[10px] text-muted-foreground uppercase font-black tracking-wider">Conversational Practice</p>
                  </div>
                </div>
                <span className="bg-emerald-500 text-white font-black text-xs px-3 py-1 rounded-lg">
                  +{result.xpEarned} XP
                </span>
              </div>

              <div className="pt-4 flex flex-col gap-3">
                <Button 
                  onClick={() => setScreen('lessons')} 
                  className="w-full h-12 bg-primary hover:bg-primary/95 font-bold uppercase text-[10px] tracking-widest rounded-xl transition-all"
                >
                  Practice Different Script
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
          </motion.main>
        )}
      </AnimatePresence>
    </div>
  );
};
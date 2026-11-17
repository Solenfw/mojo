import type { Ref } from 'react';
import type { BlankRead } from '@/types/api.generated';
import { submitOnEnter } from '@/lib/practice/ime';

export type BlankState = 'idle' | 'right' | 'wrong';

interface Props {
  blank: BlankRead;
  value: string;
  onChange: (value: string) => void;
  state: BlankState;
  disabled?: boolean;
  /** Called on Enter, never while the IME is composing. */
  onEnter?: () => void;
  onFocus?: () => void;
  inputRef?: Ref<HTMLInputElement>;
}

/** An inline blank inside running Japanese text; grows with what is typed (the answer stays on the server). */
export function BlankInput({ blank, value, onChange, state, disabled, onEnter, onFocus, inputRef }: Props) {
  return (
    <input
      ref={inputRef}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      onKeyDown={onEnter ? submitOnEnter(onEnter) : undefined}
      onFocus={onFocus}
      disabled={disabled}
      lang="ja"
      autoComplete="off"
      spellCheck={false}
      aria-label="Blank"
      data-blank-id={blank.id}
      size={Math.max(6, Array.from(value).length * 2 + 1)}
      className={`mx-1 inline-block align-baseline rounded-lg border-b-2 px-2 py-0.5 text-center font-jp text-base outline-none transition-colors max-w-full ${
        state === 'idle'
          ? 'border-primary/40 bg-secondary/40 focus:border-primary focus:bg-white'
          : state === 'right'
            ? 'border-emerald-400 bg-emerald-50 text-emerald-800'
            : 'border-red-400 bg-red-50 text-red-800'
      }`}
    />
  );
}

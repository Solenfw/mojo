import type { KeyboardEvent } from 'react';

/**
 * True while an IME (Japanese input) is composing. Safari reports isComposing = false on the Enter
 * that confirms a conversion, but still sends keyCode 229 for it, so both are checked.
 */
export const isImeComposing = (event: KeyboardEvent) =>
  event.nativeEvent.isComposing || event.keyCode === 229;

/**
 * onKeyDown handler that calls `submit` on Enter, but never while composing (the Enter that confirms
 * a kana→kanji conversion must not submit). Shift+Enter is left alone so textareas can add a line.
 */
export const submitOnEnter =
  (submit: () => void) =>
  (event: KeyboardEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    if (event.key !== 'Enter' || event.shiftKey || isImeComposing(event)) return;
    event.preventDefault();
    submit();
  };

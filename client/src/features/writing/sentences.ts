/** Sentences ended by 。！？ (or their half-width forms) or a line break; the server counts the same way. */
export const countSentences = (text: string) =>
  text.split(/[。！？.!?\n]+/).filter((sentence) => sentence.trim()).length;

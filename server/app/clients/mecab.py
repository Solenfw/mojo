from __future__ import annotations

from pathlib import Path


class MeCabTokenizer:
    def __init__(self) -> None:
        self._tagger = None
        self._init_error: str | None = None
        self._ensure_tagger()

    def _ensure_tagger(self) -> None:
        if self._tagger is not None or self._init_error is not None:
            return

        try:
            import MeCab
        except ModuleNotFoundError:
            self._init_error = (
                "MeCab tokenizer is unavailable because required dependencies "
                "(`mecab-python3` and a UniDic dictionary package) are not installed."
            )
            return

        dictionary_dir = None
        try:
            import unidic

            candidate_dir = Path(unidic.DICDIR)
            if (candidate_dir / "mecabrc").exists():
                dictionary_dir = str(candidate_dir)
        except ModuleNotFoundError:
            pass

        if dictionary_dir is None:
            try:
                import unidic_lite

                dictionary_dir = unidic_lite.DICDIR
            except ModuleNotFoundError:
                self._init_error = (
                    "MeCab tokenizer is unavailable because no usable UniDic dictionary "
                    "package (`unidic` with downloaded data or `unidic-lite`) is installed."
                )
                return

        try:
            self._tagger = MeCab.Tagger(f"-r /dev/null -d {dictionary_dir}")
        except Exception as exc:  # pragma: no cover - depends on local dictionary install
            self._init_error = (
                f"MeCab tokenizer is unavailable because the UniDic dictionary could not be initialized: {exc}"
            )

    def tokenize_japanese_sentence(self, text: str) -> list[dict[str, str]]:
        if not text.strip():
            return []

        self._ensure_tagger()
        if self._tagger is None:
            raise RuntimeError(self._init_error or "MeCab tokenizer is unavailable.")

        try:
            parsed = self._tagger.parse(text) or ""
        except Exception as exc:  # pragma: no cover - depends on local MeCab runtime
            raise RuntimeError(f"MeCab tokenizer failed to parse the provided text: {exc}") from exc
        tokens: list[dict[str, str]] = []

        # unidic-lite prints one tab-separated row per word: surface, pronunciation (as said: ワ for the particle
        # は), the dictionary form's reading, lemma, part of speech, ... Punctuation has no pronunciation.
        for line in parsed.splitlines():
            if not line.strip() or line == "EOS":
                continue
            columns = line.split("\t")
            word = columns[0]
            reading = columns[1] if len(columns) > 1 and columns[1] else word
            pos = columns[4] if len(columns) > 4 else ""
            tokens.append({"word": word, "reading": reading, "pos": pos})

        return tokens

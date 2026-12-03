import ast
import os
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch

import docx
import pymupdf
from pptx import Presentation
from pptx.util import Inches

from parsers import DocumentParser
from stt_engine import STTEngine
from tts_engine import TTSEngine


class TestDocumentParser(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)

    def test_txt_extract_and_export(self):
        path = os.path.join(self.tmpdir.name, "sample.txt")
        with open(path, "wb") as f:
            f.write(b"Hello world\n\xff\xfeInvalid bytes")
        text = DocumentParser.extract_text(path)
        self.assertIn("Hello world", text)
        self.assertIn("\ufffd", text)

        out_txt = os.path.join(self.tmpdir.name, "out.txt")
        DocumentParser.export_text("Exported line", out_txt)
        with open(out_txt, "r", encoding="utf-8") as f:
            self.assertEqual(f.read(), "Exported line")

    def test_docx_extract_paragraphs_and_tables(self):
        path = os.path.join(self.tmpdir.name, "sample.docx")
        doc = docx.Document()
        doc.add_paragraph("Title Paragraph")
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Col1"
        table.cell(0, 1).text = "Col2"
        doc.save(path)

        extracted = DocumentParser.extract_text(path)
        self.assertIn("Title Paragraph", extracted)
        self.assertIn("Col1 | Col2", extracted)

    def test_pptx_extract_order_tables_and_notes(self):
        path = os.path.join(self.tmpdir.name, "sample.pptx")
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        # Add bottom box first, top box second to verify spatial sorting
        tb_bottom = slide.shapes.add_textbox(Inches(1), Inches(4), Inches(4), Inches(1))
        tb_bottom.text_frame.text = "Bottom text"
        tb_top = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1))
        tb_top.text_frame.text = "Top text"
        slide.notes_slide.notes_text_frame.text = "Speaker note here"
        prs.save(path)

        extracted = DocumentParser.extract_text(path)
        self.assertLess(extracted.index("Top text"), extracted.index("Bottom text"))
        self.assertIn("Notes:\nSpeaker note here", extracted)

    def test_pdf_clean_and_extract(self):
        path = os.path.join(self.tmpdir.name, "sample.pdf")
        doc = pymupdf.open()
        for i in range(1, 4):
            page = doc.new_page()
            page.insert_text((72, 50), "Confidential Header")
            page.insert_text((72, 120), f"Body content on page {i} with hyphen-\nated word.")
            page.insert_text((72, 760), f"Page {i}")
        doc.save(path)
        doc.close()

        extracted = DocumentParser.extract_text(path)
        self.assertNotIn("Confidential Header", extracted)
        self.assertIn("hyphenated word.", extracted)
        self.assertNotIn("Page 1", extracted)

    def test_validation_and_security_guards(self):
        with self.assertRaises(FileNotFoundError):
            DocumentParser.extract_text(os.path.join(self.tmpdir.name, "missing.txt"))

        bad_ext = os.path.join(self.tmpdir.name, "evil.exe")
        with open(bad_ext, "wb") as f:
            f.write(b"MZ")
        with self.assertRaises(ValueError):
            DocumentParser.extract_text(bad_ext)

        with self.assertRaises(ValueError):
            DocumentParser.export_text("hi", os.path.join(self.tmpdir.name, "bad.exe"))

        big_txt = os.path.join(self.tmpdir.name, "big.txt")
        with open(big_txt, "w", encoding="utf-8") as f:
            f.write("x" * 100)
        with patch.object(DocumentParser, "MAX_FILE_SIZE_BYTES", 10):
            with self.assertRaises(ValueError):
                DocumentParser.extract_text(big_txt)


class TestTTSEngine(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.engine = TTSEngine(output_dir=self.tmpdir.name)
        self.addCleanup(lambda: self.engine.shutdown(clean_cache=True))

    def test_normalize_and_chunking(self):
        raw = "# Heading\n**Bold** and *italic*.\n• Bullet one\nVisit https://example.com now."
        norm = TTSEngine.normalize_text_for_tts(raw)
        self.assertNotIn("#", norm)
        self.assertNotIn("**", norm)
        self.assertIn("web link", norm)

        long_sentence = " ".join(["word"] * 500)
        chunks = self.engine._chunk_text(long_sentence, max_chars=200)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(c) <= 200 for c in chunks))

    def test_rate_pitch_validation(self):
        self.assertEqual(TTSEngine.validate_rate("+15%"), "+15%")
        self.assertEqual(TTSEngine.validate_pitch("-10Hz"), "-10Hz")
        for bad in ["15%", "+15%; ls", "fast", ""]:
            with self.assertRaises(ValueError):
                TTSEngine.validate_rate(bad)
        for bad_p in ["10Hz", "+10", "+0Hz; whoami"]:
            with self.assertRaises(ValueError):
                TTSEngine.validate_pitch(bad_p)

    def test_parallel_synthesis_and_cache_hit(self):
        call_count = 0

        class FakeCommunicate:
            def __init__(self, text, voice, rate="+0%", pitch="+0Hz"):
                nonlocal call_count
                call_count += 1
                self.text = text

            async def stream(self):
                yield {"type": "audio", "data": self.text.encode("utf-8") + b"|"}

        progress_events = []
        first_chunks = []
        text = ("Sentence one. " * 120).strip()  # > 1500 chars -> multiple chunks

        with patch("tts_engine.edge_tts.Communicate", FakeCommunicate):
            out1 = self.engine.generate_audio_sync(
                text,
                "Aria — US Female",
                rate="+0%",
                pitch="+0Hz",
                on_progress=lambda d, t: progress_events.append((d, t)),
                on_first_chunk_ready=lambda p: first_chunks.append(p),
            )
            self.assertTrue(os.path.isfile(out1))
            self.assertEqual(len(first_chunks), 1)
            self.assertTrue(os.path.isfile(first_chunks[0]))
            self.assertTrue(self.engine.has_queued_chunks())
            self.assertGreater(call_count, 1)
            self.assertEqual(progress_events[-1][0], progress_events[-1][1])

            prev_calls = call_count
            out2 = self.engine.generate_audio_sync(
                text, "Aria — US Female", rate="+0%", pitch="+0Hz"
            )
            self.assertEqual(out1, out2)
            self.assertEqual(call_count, prev_calls)  # Cache hit!

            # Changing rate must miss cache
            out3 = self.engine.generate_audio_sync(
                text, "Aria — US Female", rate="+15%", pitch="+0Hz"
            )
            self.assertNotEqual(out1, out3)
            self.assertGreater(call_count, prev_calls)

    def test_export_audio_validation(self):
        with self.assertRaises(FileNotFoundError):
            self.engine.export_audio(os.path.join(self.tmpdir.name, "out.mp3"))

        sample = os.path.join(self.tmpdir.name, "speech_test.mp3")
        with open(sample, "wb") as f:
            f.write(b"ID3test")
        self.engine.current_audio_file = sample

        with self.assertRaises(ValueError):
            self.engine.export_audio(os.path.join(self.tmpdir.name, "out.wav"))

        dest = os.path.join(self.tmpdir.name, "exported.mp3")
        self.engine.export_audio(dest)
        self.assertTrue(os.path.isfile(dest))


class TestSTTEngine(unittest.TestCase):
    def setUp(self):
        self.stt = STTEngine()

    def test_format_text_grammar(self):
        raw = "hello world comma i'm testing vocal flow period how are you question mark"
        formatted = self.stt.format_text_grammar(raw)
        self.assertEqual(formatted, "Hello world, I'm testing VocalFlow. How are you?")

        # Smart question detection, intro comma, filler cleanup, and contractions
        q_raw = "um hello can you listen to me"
        self.assertEqual(self.stt.format_text_grammar(q_raw), "Hello, can you listen to me?")
        self.assertEqual(
            self.stt.format_text_grammar("i dont think we cant do it"),
            "I don't think we can't do it.",
        )

    def test_transcribe_audio_file_validation(self):
        with self.assertRaises(FileNotFoundError):
            self.stt.transcribe_audio_file("nonexistent_audio.wav")
        tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
        tmp.close()
        self.addCleanup(lambda: os.path.exists(tmp.name) and os.remove(tmp.name))
        with self.assertRaises(ValueError):
            self.stt.transcribe_audio_file(tmp.name)

    def test_select_best_transcript(self):
        result = {
            "alternative": [
                {"transcript": "low conf", "confidence": 0.4},
                {"transcript": "high conf", "confidence": 0.95},
            ]
        }
        self.assertEqual(STTEngine._select_best_transcript(result), "high conf")
        self.assertEqual(STTEngine._select_best_transcript({}), "")

    def test_language_validation(self):
        self.assertEqual(STTEngine.validate_language("en-US"), "en-US")
        for bad in ["", "en-US; rm -rf /", "12345"]:
            with self.assertRaises(ValueError):
                STTEngine.validate_language(bad)

    def test_continuous_dictation_does_not_autostop(self):
        captured_cb = {}
        ready_flag = []

        def fake_listen_in_bg(mic, cb, phrase_time_limit=30):
            captured_cb["fn"] = cb
            return lambda wait_for_stop=False: None

        with patch("stt_engine.sr.Microphone") as mock_mic, patch.object(
            self.stt.recognizer, "adjust_for_ambient_noise"
        ), patch.object(
            self.stt.recognizer, "listen_in_background", side_effect=fake_listen_in_bg
        ), patch.object(
            self.stt.recognizer,
            "recognize_google",
            return_value={"alternative": [{"transcript": "first phrase", "confidence": 0.9}]},
        ):
            mock_mic.return_value.__enter__.return_value = MagicMock()
            results = []
            errors = []
            self.stt.start_toggle_dictation(
                on_success=results.append,
                on_error=errors.append,
                on_ready=lambda: ready_flag.append(True),
            )
            # Wait briefly for starter thread
            for _ in range(50):
                if "fn" in captured_cb:
                    break
                time.sleep(0.02)

            self.assertIn("fn", captured_cb)
            captured_cb["fn"](self.stt.recognizer, MagicMock())
            self.assertTrue(self.stt.is_dictating)  # Still dictating!
            captured_cb["fn"](self.stt.recognizer, MagicMock())
            self.assertEqual(len(results), 2)
            self.assertEqual(errors, [])
            self.stt.stop_dictation()
            self.assertFalse(self.stt.is_dictating)


class TestSecurityStaticAudit(unittest.TestCase):
    def test_no_unsafe_calls_in_source(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        py_files = ["app.py", "parsers.py", "stt_engine.py", "tts_engine.py", "ui_components.py"]
        forbidden_names = {"eval", "exec", "compile"}
        for fname in py_files:
            path = os.path.join(root, fname)
            with open(path, "r", encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=fname)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name) and node.func.id in forbidden_names:
                        self.fail(f"Forbidden call {node.func.id} in {fname}")
                    if isinstance(node.func, ast.Attribute) and node.func.attr == "system":
                        self.fail(f"Forbidden .system() call in {fname}")
                    for kw in node.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            self.fail(f"Forbidden shell=True in {fname}")


if __name__ == "__main__":
    unittest.main()

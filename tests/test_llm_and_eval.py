"""Unit tests for LLM client, prompts, and evaluation logic. (Owner: B)"""
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import MagicMock, patch

from app import config, llm, prompts
from app.models import GenerateResult
from eval import evaluate as eval_mod


class TestPrompts(unittest.TestCase):
    def test_format_schema_sorts_tables_and_lists_columns(self) -> None:
        schema = {"Track": ["TrackId", "Name"], "Album": ["AlbumId", "Title"]}
        formatted = prompts.format_schema(schema)
        self.assertIn("- Album(AlbumId, Title)", formatted)
        self.assertIn("- Track(TrackId, Name)", formatted)
        self.assertLess(formatted.index("Album"), formatted.index("Track"))

    def test_clean_sql_strips_markdown_fences_and_prefix(self) -> None:
        raw = "```sql\nSELECT COUNT(*) FROM Customer;\n```"
        self.assertEqual(prompts.clean_sql(raw), "SELECT COUNT(*) FROM Customer;")

        raw_prefixed = "SQL: SELECT * FROM Genre;"
        self.assertEqual(prompts.clean_sql(raw_prefixed), "SELECT * FROM Genre;")

    def test_templates_support_direct_format_and_builders(self) -> None:
        schema = {"Customer": ["CustomerId", "Country"]}
        gen = prompts.build_generate_prompt(schema, "How many customers?")
        self.assertIn("Customer(CustomerId, Country)", gen)
        self.assertIn("How many customers?", gen)

        direct_gen = prompts.GENERATE_TEMPLATE.format(
            schema="Customer(CustomerId)", question="Count?"
        )
        self.assertIn("Customer(CustomerId)", direct_gen)

        fix_prompt = prompts.build_fix_prompt(schema, "SELEC * FROM Customer", None)
        self.assertIn("SELEC * FROM Customer", fix_prompt)
        self.assertIn("No error message provided.", fix_prompt)

        explain_prompt = prompts.build_explain_prompt("SELECT * FROM Artist;")
        self.assertIn("SELECT * FROM Artist;", explain_prompt)


class TestLLMClient(unittest.TestCase):
    def test_missing_api_key_raises_value_error(self) -> None:
        with patch.object(config, "LLM_API_KEY", "your_key_here"):
            with self.assertRaises(ValueError):
                llm.complete("SELECT 1;")

    def test_unsupported_provider_raises_value_error(self) -> None:
        with (
            patch.object(config, "LLM_API_KEY", "test-key"),
            patch.object(config, "LLM_PROVIDER", "unknown"),
        ):
            with self.assertRaises(ValueError):
                llm.complete("SELECT 1;")

    def test_groq_provider_success(self) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "  SELECT COUNT(*) FROM Track;  "}}]
        }
        mock_client = MagicMock()
        mock_client.__enter__.return_value.post.return_value = mock_response

        with (
            patch.object(config, "LLM_API_KEY", "test-key"),
            patch.object(config, "LLM_PROVIDER", "groq"),
            patch.object(config, "MODEL_NAME", "llama-3.3-70b-versatile"),
            patch("app.llm.httpx.Client", return_value=mock_client),
        ):
            out = llm.complete("Count tracks")
            self.assertEqual(out, "SELECT COUNT(*) FROM Track;")

    def test_gemini_provider_success(self) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "SELECT COUNT(*) FROM Album;"}]}}]
        }
        mock_client = MagicMock()
        mock_client.__enter__.return_value.post.return_value = mock_response

        with (
            patch.object(config, "LLM_API_KEY", "test-key"),
            patch.object(config, "LLM_PROVIDER", "gemini"),
            patch.object(config, "MODEL_NAME", "gemini-2.0-flash"),
            patch("app.llm.httpx.Client", return_value=mock_client),
        ):
            out = llm.complete("Count albums")
            self.assertEqual(out, "SELECT COUNT(*) FROM Album;")


class TestEvaluation(unittest.TestCase):
    def test_results_match_unordered_and_numeric_normalization(self) -> None:
        pred = [[5.0, "Brazil"], [3, "France"]]
        gold = [(3, "France"), (5, "Brazil")]
        self.assertTrue(eval_mod.results_match(pred, gold, ordered=False))
        self.assertFalse(eval_mod.results_match(pred, gold, ordered=True))

    def test_eval_set_structure_and_gold_sql(self) -> None:
        eval_path = Path(__file__).resolve().parent.parent / "eval" / "eval_set.json"
        items = json.loads(eval_path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(items), 30)
        self.assertLessEqual(len(items), 50)

        db_path = Path(__file__).resolve().parent.parent / "data" / "demo.db"
        with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as conn:
            for item in items:
                self.assertIn(item["difficulty"], {"easy", "medium", "hard"})
                rows = conn.execute(item["gold_sql"]).fetchall()
                self.assertGreater(len(rows), 0, f"Item {item['id']} returned 0 rows")
                self.assertLessEqual(len(rows), 100, f"Item {item['id']} exceeded 100 rows")

    def test_evaluate_with_mocked_engine(self) -> None:
        fake_items = [
            {
                "id": 1,
                "difficulty": "easy",
                "question": "How many customers are from Brazil?",
                "gold_sql": "SELECT COUNT(*) FROM Customer WHERE Country = 'Brazil';",
            },
            {
                "id": 2,
                "difficulty": "medium",
                "question": "List AC/DC albums",
                "gold_sql": "SELECT Title FROM Album WHERE ArtistId = 1;",
            },
        ]

        def fake_generate(question: str) -> GenerateResult:
            if "Brazil" in question:
                return GenerateResult(
                    sql="SELECT COUNT(*) FROM Customer WHERE Country = 'Brazil';",
                    columns=["COUNT(*)"],
                    rows=[[5]],
                )
            return GenerateResult(sql="BAD SQL", error="syntax error")

        with (
            patch.object(eval_mod, "load_eval_set", return_value=fake_items),
            patch("app.engine.generate", side_effect=fake_generate),
        ):
            outcomes = eval_mod.evaluate()

        self.assertEqual(len(outcomes), 2)
        self.assertTrue(outcomes[0].passed)
        self.assertFalse(outcomes[1].passed)
        self.assertEqual(outcomes[1].error, "syntax error")


if __name__ == "__main__":
    unittest.main()

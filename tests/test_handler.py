"""Tests for the Lambda handler command routing."""

from unittest.mock import patch

from ig_threads_telebot.handler import lambda_handler


def _event(text: str, chat_id: int | None = 123) -> dict:
    import json

    msg = {"text": text}
    if chat_id is not None:
        msg["chat"] = {"id": chat_id}
    return {"body": json.dumps({"message": msg})}



class TestGArchiveCommand:
    @patch("ig_threads_telebot.handler.move_downloaded_to_archive")
    def test_garchive_dispatches_to_sheets_move(self, _move):
        _move.return_value = {"moved": 3, "archive_created": False}
        resp = lambda_handler(_event("/garchive"), None)

        assert resp["statusCode"] == 200
        _move.assert_called_once()
        import json

        body = json.loads(resp["body"])
        assert body["ok"] is True
        assert body["garchived"] == {"moved": 3, "archive_created": False}

    @patch("ig_threads_telebot.handler.move_downloaded_to_archive")
    def test_garchive_handles_runtime_error(self, _move):
        _move.side_effect = RuntimeError("GOOGLE_SPREADSHEET_ID environment variable is not set.")
        resp = lambda_handler(_event("/garchive"), None)
        body = __import__("json").loads(resp["body"])
        assert resp["statusCode"] == 200
        assert body["ok"] is False
        assert body["error"] == "GOOGLE_SPREADSHEET_ID environment variable is not set."

    @patch("ig_threads_telebot.handler.move_downloaded_to_archive")
    def test_garchive_handles_unexpected_error(self, _move):
        _move.side_effect = ValueError("boom")
        resp = lambda_handler(_event("/garchive"), None)
        body = __import__("json").loads(resp["body"])
        assert resp["statusCode"] == 200
        assert body["ok"] is False
        assert body["error"] == "garchive_failed"

    @patch("ig_threads_telebot.handler.append_links")
    def test_links_still_routed_when_not_a_command(self, _append):
        resp = lambda_handler(_event("https://instagram.com/p/ABC123 https://threads.net/@u/post/X"), None)
        import json

        body = json.loads(resp["body"])
        assert body == {"ok": True, "links_found": 2}
        _append.assert_called_once()


class TestStatusCountsCommand:
    @patch("ig_threads_telebot.handler.send_telegram_message")
    @patch("ig_threads_telebot.handler.format_status_counts")
    @patch("ig_threads_telebot.handler.get_status_counts")
    def test_statuscounts_success_with_chat_id(self, mock_get, mock_fmt, mock_send):
        mock_get.return_value = {
            "total": 5,
            "overall": {"PENDING": 5},
            "by_platform": {"instagram": {"PENDING": 5}},
        }
        mock_fmt.return_value = "Formatted stats"
        mock_send.return_value = True

        resp = lambda_handler(_event("/statuscounts", chat_id=999), None)
        assert resp["statusCode"] == 200
        mock_get.assert_called_once()
        mock_fmt.assert_called_once_with(mock_get.return_value)
        mock_send.assert_called_once_with(999, "Formatted stats", token="")

        import json

        body = json.loads(resp["body"])
        assert body["ok"] is True
        assert body["counts"]["total"] == 5
        assert body["message_sent"] is True

    @patch("ig_threads_telebot.handler.send_telegram_message")
    @patch("ig_threads_telebot.handler.format_status_counts")
    @patch("ig_threads_telebot.handler.get_status_counts")
    def test_statuscounts_without_chat_id(self, mock_get, mock_fmt, mock_send):
        mock_get.return_value = {"total": 0, "overall": {}, "by_platform": {}}
        mock_fmt.return_value = "No data"

        resp = lambda_handler(_event("/statuscounts", chat_id=None), None)
        assert resp["statusCode"] == 200
        mock_send.assert_not_called()

        import json

        body = json.loads(resp["body"])
        assert body["ok"] is True
        assert body["message_sent"] is False

    @patch("ig_threads_telebot.handler.send_telegram_message")
    @patch("ig_threads_telebot.handler.get_status_counts")
    def test_statuscounts_runtime_error(self, mock_get, mock_send):
        mock_get.side_effect = RuntimeError("GOOGLE_SPREADSHEET_ID environment variable is not set.")

        resp = lambda_handler(_event("/statuscounts", chat_id=999), None)
        assert resp["statusCode"] == 200
        mock_send.assert_called_once_with(
            999,
            "Error getting status counts: GOOGLE_SPREADSHEET_ID environment variable is not set.",
            token="",
        )

        import json

        body = json.loads(resp["body"])
        assert body["ok"] is False
        assert body["error"] == "GOOGLE_SPREADSHEET_ID environment variable is not set."

    @patch("ig_threads_telebot.handler.send_telegram_message")
    @patch("ig_threads_telebot.handler.get_status_counts")
    def test_statuscounts_unexpected_error(self, mock_get, mock_send):
        mock_get.side_effect = Exception("database connection failed")

        resp = lambda_handler(_event("/statuscounts", chat_id=999), None)
        assert resp["statusCode"] == 200
        mock_send.assert_called_once_with(
            999,
            "Failed to get status counts due to internal error.",
            token="",
        )

        import json

        body = json.loads(resp["body"])
        assert body["ok"] is False
        assert body["error"] == "statuscounts_failed"


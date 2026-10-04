import urllib.error
from unittest.mock import MagicMock, patch

from ig_threads_telebot.telegram import (
    extract_chat_id,
    parse_links,
    send_telegram_message,
    validate_update,
)


class TestValidateUpdate:
    def test_valid_text_message(self):
        update = {"message": {"text": "hello"}}
        assert validate_update(update) is True

    def test_valid_caption(self):
        update = {"message": {"caption": "check this out"}}
        assert validate_update(update) is True

    def test_missing_message(self):
        update = {"edited_message": {"text": "hello"}}
        assert validate_update(update) is False

    def test_empty_text(self):
        update = {"message": {"text": ""}}
        assert validate_update(update) is False

    def test_channel_post(self):
        update = {"channel_post": {"text": "some text"}}
        assert validate_update(update) is True


class TestParseLinks:
    def test_single_instagram_post(self):
        update = {"message": {"text": "Look at this https://www.instagram.com/p/ABC123/"}}
        assert parse_links(update) == ["https://www.instagram.com/p/ABC123"]

    def test_single_instagram_reel(self):
        update = {"message": {"text": "https://instagram.com/reel/XYZ789"}}
        assert parse_links(update) == ["https://instagram.com/reel/XYZ789"]

    def test_single_threads_post(self):
        update = {"message": {"text": "https://www.threads.net/@user.name/post/ABC123/"}}
        assert parse_links(update) == ["https://www.threads.net/@user.name/post/ABC123"]

    def test_multiple_links(self):
        text = (
            "Check these out:\n"
            "https://instagram.com/p/AAA\n"
            "https://threads.net/@someone/post/BBB\n"
            "https://instagram.com/reel/CCC"
        )
        update = {"message": {"text": text}}
        result = parse_links(update)
        assert len(result) == 3
        assert "https://instagram.com/p/AAA" in result
        assert "https://threads.net/@someone/post/BBB" in result
        assert "https://instagram.com/reel/CCC" in result

    def test_duplicate_links(self):
        text = "https://instagram.com/p/AAA https://instagram.com/p/AAA"
        update = {"message": {"text": text}}
        assert parse_links(update) == ["https://instagram.com/p/AAA"]

    def test_no_links(self):
        update = {"message": {"text": "just a regular message"}}
        assert parse_links(update) == []

    def test_links_in_caption(self):
        update = {"message": {"caption": "https://instagram.com/p/CAP123"}}
        assert parse_links(update) == ["https://instagram.com/p/CAP123"]

    def test_non_ig_threads_links_ignored(self):
        update = {"message": {"text": "https://twitter.com/user/status/123 https://example.com"}}
        assert parse_links(update) == []

    def test_threads_share_link(self):
        update = {"message": {"text": "https://www.threads.com/share/BAD707IrTq/"}}
        assert parse_links(update) == ["https://www.threads.com/share/BAD707IrTq"]

    def test_threads_share_link_no_www(self):
        update = {"message": {"text": "https://threads.com/share/XYZ123"}}
        assert parse_links(update) == ["https://threads.com/share/XYZ123"]

    def test_threads_post_and_share_mixed(self):
        text = (
            "https://threads.net/@user/post/AAA\n"
            "https://www.threads.com/share/BBB"
        )
        update = {"message": {"text": text}}
        result = parse_links(update)
        assert len(result) == 2
        assert "https://threads.net/@user/post/AAA" in result
        assert "https://www.threads.com/share/BBB" in result

    def test_threads_permalink(self):
        update = {
            "message": {
                "text": "https://www.threads.com/@xiaowu.369/post/Dc0AuQwk4yn"
            }
        }
        assert parse_links(update) == ["https://www.threads.com/@xiaowu.369/post/Dc0AuQwk4yn"]

    def test_threads_permalink_no_www(self):
        update = {"message": {"text": "https://threads.com/@user/post/AbC123"}}
        assert parse_links(update) == ["https://threads.com/@user/post/AbC123"]


class TestExtractChatId:
    def test_extract_from_message(self):
        update = {"message": {"chat": {"id": 12345}, "text": "hello"}}
        assert extract_chat_id(update) == 12345

    def test_extract_from_channel_post(self):
        update = {"channel_post": {"chat": {"id": -100123}, "text": "hello"}}
        assert extract_chat_id(update) == -100123

    def test_extract_missing(self):
        assert extract_chat_id({}) is None
        assert extract_chat_id({"message": {}}) is None


class TestSendTelegramMessage:
    @patch("urllib.request.urlopen")
    def test_send_success(self, mock_urlopen):
        mock_response = MagicMock()
        mock_response.status = 200
        mock_urlopen.return_value.__enter__.return_value = mock_response

        res = send_telegram_message(123, "hello", token="fake-token")
        assert res is True
        mock_urlopen.assert_called_once()
        req = mock_urlopen.call_args[0][0]
        assert req.full_url == "https://api.telegram.org/botfake-token/sendMessage"

    def test_send_no_token(self):
        with patch.dict("os.environ", {}, clear=True):
            res = send_telegram_message(123, "hello", token=None)
            assert res is False

    @patch("urllib.request.urlopen")
    def test_send_http_error(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.HTTPError("url", 400, "Bad Request", {}, None)
        res = send_telegram_message(123, "hello", token="fake-token")
        assert res is False

    @patch("urllib.request.urlopen")
    def test_send_network_error(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")
        res = send_telegram_message(123, "hello", token="fake-token")
        assert res is False


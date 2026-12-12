import errno
import unittest
from unittest.mock import MagicMock, patch

from run import available_port, main


class PortSelectionTests(unittest.TestCase):
    def test_cli_flag_dispatches_without_starting_web_server(self):
        with patch("cli.cli") as command, patch("run.uvicorn.run") as server:
            main(["--cli", "info", "https://example.com/video"])
        command.assert_called_once_with(args=["info", "https://example.com/video"], prog_name="mediadock --cli")
        server.assert_not_called()
    def test_uses_next_port_when_default_is_busy(self):
        busy = MagicMock()
        busy.__enter__.return_value.bind.side_effect = OSError(errno.EADDRINUSE, "in use")
        free = MagicMock()
        with patch("run.socket.socket", side_effect=[busy, free]):
            self.assertEqual(available_port(8000, 2), 8001)
        free.__enter__.return_value.bind.assert_called_once_with(("127.0.0.1", 8001))

    def test_other_socket_errors_are_not_hidden(self):
        denied = MagicMock()
        denied.__enter__.return_value.bind.side_effect = OSError(errno.EPERM, "denied")
        with patch("run.socket.socket", return_value=denied):
            with self.assertRaises(OSError):
                available_port(8000, 2)


if __name__ == "__main__":
    unittest.main()

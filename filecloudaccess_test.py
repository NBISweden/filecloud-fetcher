import unittest
from unittest.mock import MagicMock, patch, mock_open
import filecloudaccess

# Based on copilot generated tests


class TestFileCloudAccess(unittest.TestCase):

    @patch("filecloudaccess.requests.Session")
    def test_login_success(self, mock_session):
        # Arrange
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_session.return_value.post.return_value = mock_response

        filecloud = filecloudaccess.FileCloudAccess()
        filecloud.login(
            username="username", password="password", url="https://example.com"
        )

        mock_session.return_value.post.assert_called_once_with(
            "https://example.com/core/loginguest",
            data={"userid": "username", "password": "password", "tfa": "1"},
        )

    @patch("builtins.open", new_callable=mock_open)
    @patch("filecloudaccess.requests.Session")
    def test_download_success(self, mock_session, mock_file):
        # Arrange
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.iter_content = MagicMock(return_value=[b"chunk1", b"chunk2"])
        mock_session.return_value.post.return_value = mock_response

        filecloud = filecloudaccess.FileCloudAccess()
        filecloud.session = mock_session.return_value
        filecloud.baseurl = "http://example.com"

        filecloud.download("path/to/file", "destination/file")

        mock_session.return_value.post.assert_called_once_with(
            "http://example.com/core/downloadfile",
            data={"filepath": "path/to/file", "filename": "file"},
            stream=True,
        )
        mock_file.assert_called_once_with("destination/file", "wb")
        mock_file().write.assert_any_call(b"chunk1")
        mock_file().write.assert_any_call(b"chunk2")

    @patch("filecloudaccess.requests.Session")
    def test_download_failure(self, mock_session):
        # Arrange
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_session.return_value.post.return_value = mock_response

        filecloud = filecloudaccess.FileCloudAccess()
        filecloud.session = mock_session.return_value
        filecloud.baseurl = "http://example.com"

        with self.assertRaises(Exception) as context:
            filecloud.download("path/to/file", "destination/file")
        self.assertEqual(str(context.exception), "Download failure")


if __name__ == "__main__":
    unittest.main()

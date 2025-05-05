#
"""Implements needed functionality to talk to filecloud service to provide
listing and download
"""
import typing
import pathlib
import xml.etree.ElementTree
import requests

CHUNKSIZE = 16 * 1024 * 1024


class FileCloudAccessError(Exception):
    """Custom Exception for FileCloudAccess errors"""


class FileCloudAccess:
    """Class to maintain needed details such as service URL and session with
    cookies"""

    session: None | requests.Session = None
    baseurl: str = ""

    def login(self: typing.Self, username: str, password: str, url: str):
        """login to filecloud service

        :param username: username to use for authentication
        :param password: password to use for authentication
        :param url: base URL for service to authenticate to
        """
        self.session = requests.Session()
        self.session.headers.update(
            {"X-Requested-With": "XMLHttpRequest", "User-Agent": "Mozilla/5.0"}
        )
        form = {"userid": username, "password": password, "tfa": "1"}
        r = self.session.post(f"{url}/core/loginguest", data=form)

        if r.status_code != 200:
            self.session = None
            raise FileCloudAccessError("Login failure")

        self.session.headers.update(
            {"X-XSRF-TOKEN": self.session.cookies["X-XSRF-TOKEN-user"]}
        )
        self.baseurl = url

    def list(self: typing.Self, path: str) -> xml.etree.ElementTree.Element:
        """list available contents at service

        :param path: path to list
        """
        if not self.session:
            raise FileCloudAccessError("Need to login first")

        form = {
            "path": path,
            "start": "0",
            "limit": "10000000",
            "sendcommentinfo": "1",
            "sendaboutinfo": "1",
            "sendmetadatasetinfo": "1",
            "sortby": "name",
            "sortdir": "1",
        }
        r = self.session.post(f"{self.baseurl}/core/getfilelist", data=form)

        if r.status_code != 200:
            raise FileCloudAccessError("List failure")

        # print(r.text)
        return xml.etree.ElementTree.fromstring(r.text)

    def info(self: typing.Self, path: str) -> xml.etree.ElementTree.Element:
        """get info for specific content at service

        :param path: path to get info for
        """
        if not self.session:
            raise FileCloudAccessError("Need to login first")

        form = {"file": path, "includeextrafields": "1"}
        r = self.session.post(f"{self.baseurl}/core/fileinfo", data=form)

        if r.status_code != 200:
            raise FileCloudAccessError("Info failure")

        return xml.etree.ElementTree.fromstring(r.text)

    def download(self: typing.Self, path: str, dest: str) -> None:
        """download a single file object from service

        :param path: path to object to fetch
        :param dest: where to store object
        """
        if not self.session:
            raise FileCloudAccessError("Need to login first")

        form = {"filepath": path, "filename": pathlib.Path(path).name}
        r = self.session.post(
            f"{self.baseurl}/core/downloadfile", data=form, stream=True
        )

        if r.status_code != 200:
            raise FileCloudAccessError("Download failure")

        with open(dest, "wb") as f:
            for p in r.iter_content(chunk_size=CHUNKSIZE):
                f.write(p)

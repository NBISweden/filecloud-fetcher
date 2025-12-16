#!/usr/bin/env python3

"""
Simple CLI tool to list and fetch files from filecloud service
"""
import math
import xml.etree.ElementTree
import pathlib
import typing

import click
import yaml
import dateutil.parser

import filecloudaccess


TOOLNAME = "ffetcher"


class ConfigValues(typing.TypedDict):
    """Helper class for type safety checks"""

    username: str
    password: str
    url: str


# https://stackoverflow.com/questions/6760685/what-is-the-best-way-of-implementing-a-singleton-in-python
# pylint: disable=too-few-public-methods
class Singleton(type):
    """Singleton meta class"""

    _instances: typing.Dict[typing.Any, typing.Any] = {}

    def __new__(mcs, *args, **kwargs):
        if mcs not in mcs._instances:
            mcs._instances[mcs] = super(Singleton, mcs).__new__(mcs, *args, **kwargs)
        return mcs._instances[mcs]


class Config(metaclass=Singleton):
    """Class to manage details persistence"""

    url: str = ""
    username: str = ""
    password: str = ""
    read: bool = False
    informed: typing.List[str] = []

    def __init__(self: typing.Self) -> None:
        """ "Setup"""
        if self.read:
            return

        confdir = click.get_app_dir(app_name=TOOLNAME)

        try:
            with open(f"{confdir}/ffetcher.yaml", "rb") as cfg:
                cfgdata = dict(yaml.safe_load(cfg))
                self.read = True

                for k in ("url", "username", "password"):
                    if k in cfgdata:
                        self.__setattr__(k, cfgdata[k])
        except FileNotFoundError:
            pass

    def maybe_write(self: typing.Self, params: ConfigValues) -> None:
        """Potentially offer the chance to store details for reuse"""
        same = True
        for keyname in ("username", "password", "url"):
            key = typing.cast(typing.Literal["username", "password", "url"], keyname)
            if getattr(self, key) != params[key]:
                same = False
        if same:
            # Nothing to do
            return

        click.echo()
        click.echo("Do you want to store details for further use?")
        click.echo()
        click.secho("CREDENTIALS WILL BE STORED IN CLEAR TEXT", reverse=True)
        click.echo()

        value = click.prompt("Store details?", type=bool)
        if not value:
            click.echo("Ok, skipping store")
            return

        click.echo("Storing...")
        try:
            confdir = pathlib.Path(click.get_app_dir(app_name=TOOLNAME))
            confdir.mkdir(mode=0o700, parents=True, exist_ok=True)

            with open(f"{confdir}/ffetcher.yaml", "wb") as cfg:
                yaml.dump(params, cfg)
        except (OSError, yaml.YAMLError) as p:
            click.echo(f"Storing failed: {p}")


def default_url() -> str:
    "Return the default (if any) to use for URL"

    c = Config()
    if c.url and "url" not in c.informed:
        click.echo(f"INFO: Reusing cached value for URL: {c.url}", err=True)
        c.informed.append("url")
    return c.url


def default_username() -> str:
    "Return the default (if any) to use for username"

    c = Config()
    if c.username and "username" not in c.informed:
        click.echo(f"INFO: Reusing cached value for username: {c.username}", err=True)
        c.informed.append("username")
    return c.username


def default_password() -> str:
    "Return the default (if any) to use for password"
    c = Config()
    if c.password and "password" not in c.informed:
        click.echo("INFO: Reusing cached value for password", err=True)
        c.informed.append("password")
    return c.password


def do_browse(params: ConfigValues):
    """Stub"""
    click.echo(f"Do browse, params: {params}")


def datefixer(s: str) -> str:
    """Convert a date string according to locale"""
    d = dateutil.parser.parse(s)
    return d.strftime("%c")


@click.group(invoke_without_command=False)
@click.pass_context
@click.option("--url", default=default_url, help="Filecloud base URL")
@click.option(
    "--username",
    prompt=None if default_username() else "Username",
    default=default_username,
    help="Username at file service",
)
@click.option(
    "--password",
    prompt=None if default_password() else "Password",
    default=default_password,
    hide_input=True,
    help="Password at file service",
)
def clig(*_args, ctx=None, **_kwargs):
    """Group handler, currently not used"""
    if ctx and not ctx.invoked_subcommand:
        # Needs invoke_without_command=True to not display help
        do_browse(typing.cast(ConfigValues, ctx.params))


# https://stackoverflow.com/questions/579310/formatting-long-numbers-as-strings
def human_format(size: int, base: int) -> str:
    """Present an easy to read string representing number"""
    if size < base:
        # If less than base, don't do anything
        return str(size)

    units = ["", "K", "M", "G", "T", "P"]
    magnitude = int(math.floor(math.log(size, base)))
    return f"{size/base**magnitude:.2f}{units[magnitude]}"


def print_fileentry(
    p: xml.etree.ElementTree.Element, path: str, fullpath: bool, base: int
) -> None:
    """Print the given file entry according to options"""
    entrypath = p.find("./path")
    entrysize = p.find("./size")
    entrytype = p.find("./type")
    entrymod = p.find("./modifiediso")

    if entrysize is None or entrymod is None or entrytype is None or entrypath is None:
        click.echo("Skipping entry with missing details", err=True)
        return

    if (
        entrysize.text is None
        or entrypath.text is None
        or entrymod.text is None
        or entrytype.text is None
    ):
        click.echo("Unexpected issue, bailing out", err=True)
        return

    showsize = entrysize.text.rstrip(" B")
    if base > 1:
        showsize = human_format(int(showsize), base)

    showpath = entrypath.text.removeprefix(path).removeprefix("/")
    showmod = datefixer(entrymod.text)
    if fullpath:
        showpath = entrypath.text

    click.echo(f"{entrytype.text:<6}  {showmod:<32}  {showsize:<12}  {showpath}")


def print_direntry(p: xml.etree.ElementTree.Element, path: str, fullpath: bool) -> None:
    """Print the given directory entry according to options"""

    entrypath = p.find("./path")
    entrytype = p.find("./type")
    entrymod = p.find("./modifiediso")

    if entrytype is None or entrymod is None or entrypath is None:
        click.echo("Skipping entry with missing details", err=True)
        return

    if entrytype.text is None or entrymod.text is None or entrypath.text is None:
        click.echo("Unexpected issue, bailing out", err=True)
        return

    showpath = entrypath.text.removeprefix(path).removeprefix("/")

    if fullpath:
        showpath = entrypath.text

    click.echo(f"{entrytype.text:<6} {'':<48} {showpath}")


def do_list(
    f: filecloudaccess.FileCloudAccess,
    path: str,
    fullpath: bool = False,
    recurse: bool = False,
    base: int = 1,
):
    """List contents at the given path"""

    # Check if object exists
    info = f.info(path.rstrip("/"))

    fileentry = info.find("./entry")
    filetype = info.find("./entry/type")

    if fileentry is None and path.rstrip("/") != "/SHARED":
        click.echo(f"{path}: Not found", err=True)
        return

    if fileentry is not None and filetype is not None and filetype.text != "dir":
        print_fileentry(fileentry, path=path, fullpath=fullpath, base=base)
        return

    # Wasn't a file?
    root = f.list(path.rstrip("/"))

    total = root.find("./meta/total")

    if total is None:
        return

    entries = root.findall("./entry")
    for p in entries:
        entrypath = p.find("./path")
        isroot = p.find("./isroot")
        entrytype = p.find("./type")
        if entrypath is None or isroot is None or entrytype is None:
            click.echo("Skipping entry with missing details", err=True)
            continue

        if entrypath.text is None or isroot.text is None or entrytype.text is None:
            click.echo("Unexpected issue, skipping entry", err=True)
            continue

        if entrytype.text == "dir" and isroot.text == "1":
            if recurse:
                click.echo(f"{entrypath.text}:")
                do_list(
                    f,
                    path=f"{entrypath.text}",
                    fullpath=fullpath,
                    base=base,
                    recurse=recurse,
                )
            else:
                print_direntry(p, path=path, fullpath=fullpath)
        else:
            print_fileentry(p, path=path, fullpath=fullpath, base=base)


def get_file(f: filecloudaccess.FileCloudAccess, path: str, dest: str) -> None:
    """Fetch a single file"""
    click.echo(f"Fetching {path} to {dest}", err=True)

    if pathlib.Path(dest).exists():
        click.echo(f"Destination file {dest} exists, skipping", err=True)
        return

    pathlib.Path(dest).parent.mkdir(exist_ok=True, parents=True)
    f.download(path, dest)


def do_get(
    f: filecloudaccess.FileCloudAccess, path: str, dest: str, recurse: bool = False
) -> None:
    "Fetch path, either a single object or recursively"
    checkpath = path.rstrip("/")

    # Check if object exists
    info = f.info(checkpath)

    fileentry = info.find("./entry")
    filetype = info.find("./entry/type")

    if fileentry is None and checkpath != "/SHARED":
        click.echo(f"{path}: Not found", err=True)
        return

    if fileentry is not None and filetype is not None and filetype.text != "dir":
        # Single object, just fetch it
        if pathlib.Path(dest).is_dir():
            dest = f"{dest}/{pathlib.Path(path).name}"
        get_file(f, path=path, dest=dest)
        return

    # Simple case of direct file not true
    if not recurse:
        click.echo("Recursion off and argument not a file, bailing out", err=True)
        return

    if pathlib.Path(dest).exists() and not pathlib.Path(dest).is_dir():
        click.echo(
            "Recursive fetch but destination isn't a directory, bailing out", err=True
        )
        return

    root = f.list(checkpath)

    total = root.find("./meta/total")

    if total is None:
        return

    entries = root.findall("./entry")
    for p in entries:
        entrypath = p.find("./path")
        isroot = p.find("./isroot")
        entrytype = p.find("./type")
        if entrypath is None or isroot is None or entrytype is None:
            click.echo("Skipping entry with missing details", err=True)
            continue

        if entrypath.text is None or entrytype.text is None or isroot.text is None:
            click.echo("Unexpected issue, skipping entry", err=True)
            continue

        if entrytype.text == "dir" and isroot.text == "1":
            if recurse:
                do_get(
                    f,
                    path=f"{entrypath.text}",
                    dest=f"{dest}/{pathlib.Path(entrypath.text)}",
                    recurse=recurse,
                )
        else:
            get_file(
                f,
                path=entrypath.text,
                dest=f"{dest}/{pathlib.Path(entrypath.text).name}",
            )


@clig.command("list")
@click.option(
    "--fullpath",
    "-f",
    default=False,
    is_flag=True,
    type=bool,
    help="Show full paths for all objects",
)
@click.option(
    "--recurse",
    "-r",
    default=False,
    is_flag=True,
    type=bool,
    help="Recursive",
)
@click.option(
    "--si",
    default=False,
    is_flag=True,
    type=bool,
    help="Human readable sizes, base 1000",
)
@click.option(
    "--human-readable",
    "-h",
    default=False,
    is_flag=True,
    type=bool,
    help="Human readable sizes, base 1024",
)
@click.argument("path", default="/SHARED")
def cmd_list(
    path: str,
    fullpath: bool = False,
    recurse: bool = False,
    si: bool = False,
    human_readable: bool = False,
) -> None:
    """List contents at the given path"""

    b = 1

    if si:
        b = 1000
    if human_readable:
        b = 1024

    ctx = click.get_current_context()
    if not ctx or not ctx.parent:
        click.echo("Unexpected internal error")
        return

    f = filecloudaccess.FileCloudAccess()
    f.login(
        url=ctx.parent.params["url"],
        username=ctx.parent.params["username"],
        password=ctx.parent.params["password"],
    )

    do_list(f, path=path, fullpath=fullpath, recurse=recurse, base=b)


@clig.command()
@click.option(
    "--destination",
    "--dest",
    "-d",
    default=".",
    is_flag=False,
    type=str,
    help="Where to store",
)
@click.option(
    "--recurse",
    "-r",
    default=False,
    is_flag=True,
    type=bool,
    help="Recursive",
)
@click.argument("path")
def get(path: str, destination: str, recurse: bool) -> None:
    """Get what's at path, either a single object or recursively"""

    ctx = click.get_current_context()
    if not ctx or not ctx.parent:
        click.echo("Unexpected internal error")
        return

    f = filecloudaccess.FileCloudAccess()
    f.login(
        url=ctx.parent.params["url"],
        username=ctx.parent.params["username"],
        password=ctx.parent.params["password"],
    )

    do_get(f, path=path, recurse=recurse, dest=destination)


@clig.command()
def browse() -> None:
    """Browse interactively (stub for now)"""
    click.echo("Browse")
    ctx = click.get_current_context()
    if not ctx or not ctx.parent:
        click.echo("Unexpected internal error")
        return

    do_browse(typing.cast(ConfigValues, ctx.parent.params))


if __name__ == "__main__":
    clig()

"""The AudioAddict radio networks. One account (and one Premium subscription)
covers all of them; favorites are kept separately per network."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Network:
    key: str        # the API's name for it, e.g. "di"
    name: str       # what people call it
    listen_host: str

    @property
    def listen_base(self) -> str:
        return f"https://{self.listen_host}"


NETWORKS = {
    n.key: n
    for n in (
        Network("di", "DI.FM", "listen.di.fm"),
        Network("radiotunes", "RadioTunes", "listen.radiotunes.com"),
        Network("rockradio", "RockRadio", "listen.rockradio.com"),
        Network("jazzradio", "JazzRadio", "listen.jazzradio.com"),
        Network("classicalradio", "ClassicalRadio", "listen.classicalradio.com"),
        Network("zenradio", "ZenRadio", "listen.zenradio.com"),
    )
}

DEFAULT_NETWORKS = ["di", "radiotunes"]

# Premium stream sets, best first.
QUALITIES = {
    "premium_high": "320k MP3",
    "premium": "128k AAC",
    "premium_medium": "64k AAC-HE",
}
DEFAULT_QUALITY = "premium_high"


def get(key: str) -> Network:
    try:
        return NETWORKS[key]
    except KeyError:
        raise ValueError(f"unknown network {key!r}") from None

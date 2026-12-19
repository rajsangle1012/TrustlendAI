import os

DEFAULT_MODEL = "nvidia/nemotron-3-nano-30b-a3b"


def model():
    return os.getenv("TL_MODEL", DEFAULT_MODEL).strip()


def enabled():
    return bool(
        os.getenv("NVIDIA_API_KEY", "").strip()
        and model()
        and os.getenv("TL_SEND_SYNTHETIC") == "YES"
    )


def load_local_config(path, local=False):
    """Only accept the three Tara settings. Do not inherit unrelated shell secrets."""
    names = {"NVIDIA_API_KEY", "TL_MODEL", "TL_SEND_SYNTHETIC"}
    for name in names:
        os.environ.pop(name, None)
    if local or not path.exists():
        return False
    config = {}
    for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if (
            value
            and value[0] in ("'", '"')
            and len(value) > 1
            and value[0] == value[-1]
        ):
            value = value[1:-1].strip()
        if (
            not sep
            or key not in names
            or key in config
            or not value.isascii()
            or not value.isprintable()
            or " " in value
        ):
            raise ValueError(
                f"Check .env line {number} against .env.example. Values hidden."
            )
        config[key] = value
    if config.get("TL_SEND_SYNTHETIC", "NO") not in ("YES", "NO"):
        raise ValueError("TL_SEND_SYNTHETIC must be YES or NO.")
    if config.get("TL_MODEL", "").lower().startswith("nvapi-"):
        raise ValueError("Put the private key on the NVIDIA_API_KEY line only.")
    if config.get("NVIDIA_API_KEY") and not config["NVIDIA_API_KEY"].startswith(
        "nvapi-"
    ):
        raise ValueError(
            "Check NVIDIA_API_KEY in .env. Expected a fresh NVIDIA API Catalog key."
        )
    if config.get("NVIDIA_API_KEY") and config.get("TL_SEND_SYNTHETIC") == "YES":
        os.environ.update(config)
    return enabled()

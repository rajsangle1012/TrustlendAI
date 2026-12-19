"""Optional private NVIDIA prompt. Do not launch with file redirection."""

import getpass
import os
import sys
import warnings


def configure():
    from settings import model

    os.environ.pop("NVIDIA_API_KEY", None)
    os.environ.pop("TL_SEND_SYNTHETIC", None)
    print("\nTrustLendAI | Sample data only")
    print("Press Enter to use local retrieval with no hosted inference.")
    print("Or enter a fresh NVIDIA key to allow questions and retrieved excerpts")
    print("to go to NVIDIA for this session. Check your developer quota first.")
    if sys.stdin.isatty():
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                value = getpass.getpass("Private key (hidden, optional): ").strip()
        except (getpass.GetPassWarning, EOFError):
            value = ""
        if value:
            os.environ["NVIDIA_API_KEY"] = value
            os.environ["TL_SEND_SYNTHETIC"] = "YES"
            print(
                "Model configured:",
                model(),
                "| Test with Tara > Flags. No call made yet.",
            )
            return
    print("Using local retrieval.")

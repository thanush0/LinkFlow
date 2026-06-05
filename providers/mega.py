"""
MEGA Provider
Handles public MEGA.nz share links.

MEGA encrypts all files client-side with keys embedded in the URL fragment
(after #).  The only compliant, non-DRM-bypassing approach for a bot is to
use the official MEGA SDK / mega.py library which replicates the same
client-side decryption a browser performs using keys the file owner shared.

This provider uses the `mega.py` library (pip install mega.py).
No credentials are required for public links – only the key in the URL
fragment is used, exactly as a browser would do.
"""

import re
import logging
from typing import Tuple, Optional

from providers import BaseProvider, ProviderError
from models import VideoInfo

logger = logging.getLogger(__name__)

_MEGA_RE = re.compile(r"mega\.(?:nz|co\.nz)/(?:file/|#!)")


class MegaProvider(BaseProvider):
    name = "MEGA"

    def can_handle(self, url: str) -> bool:
        return bool(_MEGA_RE.search(url))

    async def extract(self, url: str) -> VideoInfo:
        try:
            from mega import Mega  # type: ignore
        except ImportError:
            raise ProviderError(
                "mega.py is not installed. Add `mega.py` to requirements.txt."
            )

        try:
            # mega.Mega() without login accesses public files only
            m = Mega()
            info = m.get_public_url_info(url)

            filename: str = info.get("n", "mega_file")
            size_bytes: Optional[int] = info.get("s")
            title = filename.rsplit(".", 1)[0]

            # The direct_url for MEGA is the original share URL;
            # actual streaming requires the MEGA client to decrypt chunks.
            # We expose the original URL and let the download service
            # use mega.py to download the file properly.
            return VideoInfo(
                title=title,
                filename=filename,
                size=self._format_size(size_bytes),
                size_bytes=size_bytes,
                direct_url=url,   # mega.py download handles the URL
                provider=self.name,
                url=url,
            )
        except ProviderError:
            raise
        except Exception as exc:
            logger.error("MEGA extraction failed: %s", exc)
            raise ProviderError(f"Could not extract MEGA file info: {exc}")

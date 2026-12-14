"""等体积压缩和原尺寸图片共用的逐字节复制。"""

from pathlib import Path
from tempfile import NamedTemporaryFile

from imagevideoprocess.core.errors import ProcessingError
from imagevideoprocess.core.progress import CancelToken, ProgressFn
from imagevideoprocess.core.result import ProcessResult
from imagevideoprocess.media.media_info import MediaInfo
from imagevideoprocess.runtime.paths import processed_dir, unique_path


def copy_original(
    info: MediaInfo,
    out_dir: str | Path | None,
    tag: str,
    verb: str,
    token: CancelToken,
    progress: ProgressFn,
) -> ProcessResult:
    """分块复制，取消或出错时清理临时文件。"""
    token.raise_if_cancelled()
    src = info.path
    folder = Path(out_dir) if out_dir else processed_dir()
    folder.mkdir(parents=True, exist_ok=True)
    written = 0
    with NamedTemporaryFile(dir=folder, suffix=".part", delete_on_close=False) as temp:
        with src.open("rb") as source:
            while chunk := source.read(1024 * 1024):
                token.raise_if_cancelled()
                written += temp.write(chunk)
                progress(min(99, written * 100 // info.size_bytes))
        temp.close()
        token.raise_if_cancelled()
        if written != info.size_bytes:
            raise ProcessingError("复制期间源文件大小发生变化，请重新载入")
        dest = unique_path(folder / f"{src.stem}_{tag}{src.suffix.lower()}")
        Path(temp.name).rename(dest)
    progress(100)
    return ProcessResult(
        outputs=[dest],
        source_path=src,
        source_bytes=info.size_bytes,
        output_bytes=written,
        verb=verb,
        note="已原样复制",
    )

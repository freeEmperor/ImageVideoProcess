"""缩放功能测试。"""

from __future__ import annotations

from fractions import Fraction

import av
import numpy as np
import pytest
from media_factory import make_image, make_video

from imagevideoprocess.core.errors import InvalidParameterError
from imagevideoprocess.media import media_info, video_ops
from imagevideoprocess.operations import resize


def test_resize_image(tmp_dir) -> None:
    """缩放图片：分辨率正确，文件名带 宽x高。"""
    src = make_image(tmp_dir / "photo.jpg", size=(1200, 800))
    result = resize.resize_image(src, 600, 400, out_dir=tmp_dir / "out")
    out = result.outputs[0]
    assert out.name == "photo_600x400.jpg"
    info = media_info.probe(out)
    assert (info.width, info.height) == (600, 400)
    assert result.verb == "缩放"


@pytest.mark.parametrize(
    ("width", "height"),
    [(1201, 400), (600, 801), (1300, 900), (0, 100), (-5, 100)],
)
def test_resize_image_rejects_bad_size(tmp_dir, width: int, height: int) -> None:
    """宽高必须都是正数，且都不能超过原尺寸。"""
    src = make_image(tmp_dir / "photo.jpg", size=(1200, 800))
    with pytest.raises(InvalidParameterError):
        resize.resize_image(src, width, height, out_dir=tmp_dir / "out")


def test_resize_original_image(tmp_dir) -> None:
    src = make_image(tmp_dir / "photo.jpg", size=(321, 181))
    result = resize.resize(src, 321, 181, out_dir=tmp_dir / "out")
    assert result.outputs[0].name == "photo_321x181.jpg"
    assert result.outputs[0].read_bytes() == src.read_bytes()


def test_resize_original_video_with_audio(tmp_dir) -> None:
    src = make_video(tmp_dir / "clip.mp4", seconds=1, fps=24)
    output = resize.resize(src, 320, 180, out_dir=tmp_dir / "out").outputs[0]
    assert media_info.probe(output).audio_codec == "aac"
    with av.open(str(output)) as container:
        assert len(list(container.decode(video=0))) == 24


def test_repair_invalid_timestamps() -> None:
    previous = None
    result = []
    for pts in (None, 120, 120, 90, None, 210):
        previous = video_ops._repair_pts(pts, previous, step=10, start=100)
        result.append(previous)
    assert result == [100, 120, 130, 140, 150, 210]


def test_resize_video(tmp_dir) -> None:
    """缩放视频：重新编码并保留音频，输出分辨率正确。"""
    src = make_video(tmp_dir / "clip.mp4", seconds=1.0, fps=24, size=(320, 180))
    result = resize.resize_video(src, 160, 90, out_dir=tmp_dir / "out")
    out = result.outputs[0]
    assert out.name == "clip_160x90.mp4"
    info = media_info.probe(out)
    assert (info.width, info.height) == (160, 90)
    assert info.audio_codec == "aac", "音频轨道应当被保留"


def test_resize_video_rounds_to_even(tmp_dir) -> None:
    """奇数分辨率会向下取偶，文件名用实际输出尺寸。"""
    src = make_video(tmp_dir / "clip.mp4", seconds=1.0, fps=24, size=(320, 180))
    result = resize.resize_video(src, 161, 91, out_dir=tmp_dir / "out")
    assert result.outputs[0].name == "clip_160x90.mp4"
    assert "取偶" in result.note


@pytest.mark.parametrize("target", [(48, 32), (97, 65)])
def test_resize_video_preserves_variable_frame_timestamps(tmp_dir, target) -> None:
    """帧间隔不均且有 B 帧时，缩放后每一帧都应在原来的时刻显示。"""
    src = tmp_dir / "variable.mp4"
    ticks = [0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 12, 13]
    time_base = Fraction(1, 120)
    pixels = np.zeros((65, 97, 3), dtype=np.uint8)
    with av.open(str(src), "w") as container:
        stream = container.add_stream("libx264", rate=120)
        stream.width, stream.height = 97, 65
        stream.pix_fmt = "yuv444p"
        stream.options = {"x264-params": "bframes=2:b-adapt=0"}
        for tick in ticks:
            frame = av.VideoFrame.from_ndarray(pixels, format="rgb24")
            frame.pts = tick
            frame.time_base = time_base
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)

    result = resize.resize_video(src, *target, out_dir=tmp_dir / "out")
    with av.open(str(result.first_output)) as container:
        stream = container.streams.video[0]
        assert (stream.width, stream.height) == target
        dts = [p.dts for p in container.demux(stream) if p.dts is not None]
        assert len(dts) == len(ticks)
        assert all(a < b for a, b in zip(dts, dts[1:], strict=False))
    with av.open(str(result.first_output)) as container:
        assert [frame.pts * frame.time_base for frame in container.decode(video=0)] == [
            tick * time_base for tick in ticks
        ]


def test_resize_dispatch(tmp_dir) -> None:
    """统一入口按文件类型分派。"""
    image = make_image(tmp_dir / "a.png", size=(400, 300))
    result = resize.resize(image, 200, 150, out_dir=tmp_dir / "out")
    assert result.outputs[0].name == "a_200x150.png"
    assert media_info.probe(result.outputs[0]).resolution_text == "200 × 150"

# 架构与目录

| 目录 | 职责 |
| --- | --- |
| src/imagevideoprocess/core | 公共错误、结果、进度与取消令牌 |
| src/imagevideoprocess/operations | 压缩、缩放、转换、裁剪、抽帧与超分流程 |
| src/imagevideoprocess/media | 图片编解码、视频与音频处理、媒体信息 |
| src/imagevideoprocess/runtime | 输出路径、环境诊断、发布自检 |
| src/imagevideoprocess/gui | 窗口、功能面板、复用控件与后台任务 |
| src/imagevideoprocess/resources | 随应用发布的图标 |
| tests/unit / integration / gui | 环境隔离、媒体功能、GUI 行为测试 |
| tests/support | 现场生成测试媒体，避免保存大素材 |
| scripts | 日常启动、检查、构建和图标生成 |
| packaging | 唯一正式 spec 构建配置 |
| docs/history | 旧需求和过期交接资料 |
| build / dist | 可再生成的中间文件 / 发布产物 |
| processed | 用户输出，禁止当作缓存清理 |

调用方向：GUI → operations → media/core；处理模块不导入 GUI。runtime.paths 集中定义输出位置。源码与冻结模式共用包内 resources，不依赖当前工作目录。

功能面板通过 FeaturePanel 提交后台任务。等体积压缩和原尺寸图片缩放共用 `operations/_copy.py`，按块复制到临时文件，支持取消，成功后再按各自的命名规则保存。

视频缩放通过 `media/video_ops.py` 转码。支持可变帧率的容器使用源时间基，解码到结束时取出缓存帧。原分辨率模式在编码前检查每帧的显示时间戳，保留正常的帧间隔，缺失或未递增时按名义帧间隔补齐。原尺寸含奇数边时使用 YUV 4:4:4，避免取偶改变尺寸。

新增功能：在 operations 实现处理流程并验证边界，在 gui/panels 实现面板，通过注册表声明并在 panels/__init__.py 导入。不要在窗口中复制编解码逻辑。

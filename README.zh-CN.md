# PandaBuddy Community

[English](README.md) · [观看 73 秒演示](https://samfangshan.github.io/PandaBuddy-Community/) · [申请私下试用](https://docs.google.com/forms/d/e/1FAIpQLScg3aKdU_6Rlnt0Fso5yP-fX52WWFnV63vNqQwKnPXY4wJstQ/viewform?usp=header) · [资料采集与复核](research/REFRESH.md)

PandaBuddy 是一款中英双语的中国旅行规划工具。选好地点后，你可以查看预约信息的出处、按天看地图、修改顺序并导出行程。知道如何抵达一个景点，回程仍然要单独核对。

https://github.com/user-attachments/assets/6fc61ae8-92d4-43ce-99ac-1fc21b513f39

[分章节播放，支持中文字幕](https://samfangshan.github.io/PandaBuddy-Community/) · [下载 MP4](docs/demo.mp4) · [中文字幕文件](docs/demo.zh-CN.vtt) · [English captions](docs/demo.en.vtt)

这段电脑端实录使用了为演示单独采集的苏州地点、少量复核过的提示、外接模型和可选街道底图。模型协助选点，程序处理排程、日期、编辑和导出。视频已加速，行程上的时间是估计值。地图 © [OpenStreetMap 贡献者](https://www.openstreetmap.org/copyright)。

**私下试用**可以通过[这张申请表联系我](https://docs.google.com/forms/d/e/1FAIpQLScg3aKdU_6Rlnt0Fso5yP-fX52WWFnV63vNqQwKnPXY4wJstQ/viewform?usp=header)。请勿在公开 Issue 里留下联系方式或登录凭据。

## 先体验，不用申请密钥

准备 macOS、Linux 或 WSL2，Python 3.11 或 3.12，以及支持 JavaScript 的现代浏览器。采集器写入时使用 POSIX 文件锁。前端无需构建。

```sh
git clone https://github.com/SamFangshan/PandaBuddy-Community.git
cd PandaBuddy-Community
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-export.txt
python -B -m research.sandbox
```

打开 [本地体验页](http://127.0.0.1:8777)，点击 **Plan a trip**，填写 **Amber Bay** 和 **2 days**，选择先看地点。可以切换到中文。展开纸艺园的来源，看看系统如何处理相互冲突的返程说明。把开始日期改到明年，观察短期预约提示是否消失。试试调整行程后再开地图。

体验页临时生成六个虚构地点，忽略外接模型和街道底图配置。按 Ctrl+C 停止服务会清除临时服务器文件，浏览器内的历史记录需要自行删除。只需要导出长图时，可以跳过 `requirements-export.txt`。

## 从空库建立自己的旅行资料

仓库提供程序、工作流和虚构测试用例。**实际地点、私有对话、密钥和采集原文均未随库发布。** 采集和审计只需要 Python 标准库。以苏州为例，先从三处地点开始。

1. 可选运行 `python -B discover.py suzhou Suzhou`，从城市中心附近的英文维基百科条目产生本地候选清单。核对城市、分馆、名称和具体位置。搜到一个名称只说明有这个候选。
2. 用下列命令从 Wikidata 获取选中的地点。需要能访问相应的 HTTPS 接口。先看提议中的名称、ID、坐标和来源，发现不合适的地点就修改标题列表重跑。

```sh
python -B collect.py wiki suzhou --area Suzhou --area-zh 苏州 \
  --titles "Suzhou Museum" "Lion Grove Garden" "Humble Administrator's Garden"
```

3. 把下方的占位符换成上一步末尾 `Candidate` 后面的完整摘要。核对后再应用。发布只替换本机的同名资料集。基础版本已经变化或者记录意外减少时程序会停止。

```sh
candidate='REPLACE_WITH_THE_64_CHARACTER_CANDIDATE_DIGEST'
python -B collect.py review "$candidate"
python -B collect.py apply "$candidate"
python -B collect.py status
python -B collect.py audit
python -B server.py
```

4. 打开 [本地服务](http://127.0.0.1:8765) 并搜索“苏州”。现在有了地点，预约、证件、接驳和返程仍要分别取证。照 `.runtime/fieldwork/review.csv` 的问题，向场馆、承运方等可用来源核实，并[导入带日期的说明](research/REFRESH.md#add-a-reviewed-note)。补完再跑 `audit` 查看缺口。

[采集、重建与回滚](research/REFRESH.md) · [评测和故障复查](research/EVALUATION.md) · [部署与接口](DEPLOYMENT.md) · [第三方许可](NOTICE.md)

## 信息怎么进入行程

| 步骤 | 程序做什么 | 仍需确认的部分 |
| --- | --- | --- |
| 选点 | 根据中英文名称、城市、别名和主题排序 | 同名地点、分馆与缺失坐标 |
| 查依据 | 按地点、主题和旅行日期筛选已审核资料，冲突时隐藏说法 | 实时余量、入场资格和支付结果 |
| 排日程 | 按区域和直线距离减少折返，单查每个游览日最后一站的回程依据 | 实际路况、接驳和末班 |
| 修改导出 | 保留旧版，可显示或隐藏估算时间，按选中地点生成长图、PDF 或 Word | 出发前再查开放与交通安排 |

最多规划 14 天、42 站，每天最多 5 站。地图上的连线表示访问顺序。具体路线请用地图服务查询。本地检索使用词语和名称匹配。开启模型后，自由生成的文字仍可能有误，引用的地点存在也无法保证整段话正确。

## 部署和可选能力

| 用途 | 条件 |
| --- | --- |
| 本地搜索、规划、地图标记和长图 | 安装 `requirements.txt` 并发布审核过的资料，无需外部账号。 |
| PDF 和 Word | 加装 `requirements-export.txt`。 |
| 模型辅助选点和问答 | 设置 `PANDA_MODEL_BASE` 和 `PANDA_MODEL`。有需要时用 `PANDA_MODEL_KEY_FILE` 指向容器或本机内的密钥文件。`PANDA_MODEL_TOOLS=1` 开启有限次只读工具调用。 |
| 给外部智能体查询 | 加装 `requirements-mcp.txt`，本机 MCP 客户端以 stdio 启动 `mcp_server.py`。 |
| 街道底图 | `PANDA_OSM_TILES=1` 允许访客主动加载。启用前核对[地图使用条件](https://operations.osmfoundation.org/policies/tiles/)。 |
| 诊断 | `PANDA_TRACE=1` 将请求编号、短版本号、阶段状态和耗时写到可写的数据目录。 |

默认只供一个可信工作空间使用，能够访问服务的客户端都能读取发布的资料。聊天历史保存在当前浏览器中。开启模型后会向配置的服务发送问题、近期上下文和相关资料。对外开放前请先阅读[部署清单](DEPLOYMENT.md)，包括 Docker 只读挂载、身份验证、HTTPS 代理、用量和隐私边界。

## 不调用模型的测试

```sh
python -m pip install -r requirements-dev.txt
make check
```

完整检查需要 Python、Make 和 Node.js。只跑 Python 可用 `python -B -m unittest discover` 和 `python -B evaluate.py --details`。虚构评测有 12 个可匹配问题、10 个应当查不到的问题、12 个证据判断和 6 个行程检查。可以试着查“琥珀湾有没有海洋馆”。资料里有这座城市，却没有海洋馆。[这个反例改变了检索方式](research/EVALUATION.md#when-the-city-matches-but-the-venue-doesnt)。结果只反映这些案例的行为。

## 许可

应用源码使用 [AGPL-3.0-only](LICENSE)。对外提供修改版网络服务时，请向使用者提供对应版本源码，并将 `PANDA_SOURCE_URL` 指向该版本。[第三方代码和数据](NOTICE.md)各有使用条件。

# 复用清单与版权

项目原创代码见根目录 MIT 许可证。安装器下载依赖和权重，源码仓库不附带二进制或医疗全文。锁文件与已安装元数据的 [逐项依赖清单](DEPENDENCIES.md) 由 scripts/licenses.py 生成，包含可选平台包。分发其他形式前需重新核对许可证和通知。

项目 | 来源与版本 | 使用方式
---|---|---
HuatuoGPT-3 | [上游](https://github.com/FreedomIntelligence/HuatuoGPT-3) · [8B 模型卡](https://huggingface.co/FreedomIntelligence/HuatuoGPT-3-8B) · [mradermacher Q4_K_M](https://huggingface.co/mradermacher/HuatuoGPT-3-8B-GGUF) | Apache-2.0，第三方转换，5,027,784,416 字节，无训练修改
HuatuoGPT-o1 | [上游](https://github.com/FreedomIntelligence/HuatuoGPT-o1) · [7B 模型卡](https://huggingface.co/FreedomIntelligence/HuatuoGPT-o1-7B) · [bartowski Q4_K_M](https://huggingface.co/bartowski/HuatuoGPT-o1-7B-GGUF) | Apache-2.0，第三方转换，4,683,074,720 字节，无训练修改
本地推理 | [node-llama-cpp 3.22.4](https://github.com/withcatai/node-llama-cpp) · [llama.cpp](https://github.com/ggml-org/llama.cpp) | MIT，Windows Vulkan / CPU，项目编写请求与输出约束，未修改框架
网页 | [React](https://github.com/facebook/react) 19.2.4、[Vite](https://github.com/vitejs/vite) 7.3.8、[Tailwind](https://github.com/tailwindlabs/tailwindcss) 4.1.13、[Lucide](https://github.com/lucide-icons/lucide) 0.542.0 | 前三者 MIT，图标 ISC，品牌插画为项目 SVG
后端 | [FastAPI](https://github.com/fastapi/fastapi)、[Pydantic](https://github.com/pydantic/pydantic)、[SQLAlchemy](https://github.com/sqlalchemy/sqlalchemy)、[SQLite](https://sqlite.org/fts5.html) | 前三者 MIT，SQLite 公有领域。自行实现状态机、稀疏向量、检索和医疗限制
测试 | [pytest](https://github.com/pytest-dev/pytest)、[Playwright](https://github.com/microsoft/playwright) | MIT 和 Apache-2.0。病例全部手工合成，无患者数据集或 Synthea 导入
医学资料 | [来源清单](KNOWLEDGE.md) | 自撰事实摘要与一条 CDC 短引。引用链接不授权转载全文，不引入商业试剂图像或标志

**Source: CDC. 引用及链接不表示 CDC、ATSDR、HHS 或美国政府认可本项目、产品或任何试剂。** 见 [CDC 材料使用条件](https://www.cdc.gov/other/agencymaterials.html)。具体材料仍须核对署名、第三方权利和地域限制。

权重 SHA-256 核验值分别为 09b02b8142c6456a41c5e913b71258d32e6afe02bec831a31381e1e95b0add28 和 4643521a184cb26df0f7c57da9aead0c632b286a9aff103c9f9dca4dc059abd7。下载与加载时均校验。模型、框架与第三方医学来源均不代表临床认可。

## V3 增量

- [BAAI/bge-small-zh-v1.5](https://huggingface.co/BAAI/bge-small-zh-v1.5) 标注 MIT。[Xenova ONNX 转换](https://huggingface.co/Xenova/bge-small-zh-v1.5/tree/75c43b069aac4d136ba6bc1122f995fedcfd2781) 仅在运行时下载词表与量化编码器。模型未训练，项目编写分词、池化和混合排序。权重不装入源码包。
- [ONNX Runtime](https://github.com/microsoft/onnxruntime) 1.22.1，MIT。[NumPy](https://github.com/numpy/numpy) 2.2.6，BSD-3-Clause，二进制附属组件另有声明。仅用其推理与矩阵运算。其余锁定依赖及可选平台包见 [声明清单](DEPENDENCIES.md)。
- Windows.Media.Ocr 是系统组件，依赖本机语言包，不分发。Pillow 与 pypdf 负责图像、PDF 输入检查。V3 只增加自撰摘要、短引及书目信息，[目录](KNOWLEDGE.md) 标注了来源，未获得转载完整指南或试剂说明书的授权。
- 测试档案、对话输入、数值和报告图片模板均为项目构造的合成素材。无真实患者数据。源码分发前进行文件类型、常见密钥与依赖声明检查，未做法律认证。

## V3.1 增量

未引入新的网页或后端运行时依赖。新增澳大利亚 RCH Melbourne 的 Cough、Abdominal pain - acute、Dehydration 的书目和自撰中文事实摘要，原文版权归原发布者，不分发原文。详见 [片段清单](../reports/sources.json)。训练目录为可选离线预检，未安装或分发 PyTorch、Transformers、PEFT、TRL、bitsandbytes、原始训练权重或任何适配器。试验样本和病例由项目自行编写，仅用于合成测试。

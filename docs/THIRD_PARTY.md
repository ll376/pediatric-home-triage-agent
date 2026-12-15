# 第三方资源与许可边界

项目自有代码采用根目录 MIT 许可。仓库只提供安装清单和原创实现，不打包第三方依赖的二进制、模型权重、指南原文、试剂说明书或患者记录。安装后请保留各包附带的原始许可和作者声明。若以后分发包含依赖的构建产物，需要另行核对及附带对应声明。

- [Qwen3-0.6B-GGUF](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF) 模型卡列 Apache-2.0。安装器从 [魔搭官方仓库](https://modelscope.cn/models/Qwen/Qwen3-0.6B-GGUF) 获取 Q8_0。639446688 字节，SHA-256 为 `9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031`。
- [node-llama-cpp](https://github.com/withcatai/node-llama-cpp) 与 [llama.cpp](https://github.com/ggml-org/llama.cpp) 采用 MIT，运行时仅安装 Windows x64 CPU 包。前端使用 React、Vite、Tailwind、Lucide；后端使用 FastAPI、SQLAlchemy、Pydantic、pypdf、Pillow 等。逐包声明见 [依赖清单](DEPENDENCIES.md)，通过 scripts/licenses.py 从锁文件与本地 Python 包元数据提取。许可标识不替代上游完整条款。
- 调研了 [HuatuoGPT-3](https://github.com/FreedomIntelligence/HuatuoGPT-3)、[HuatuoGPT-o1](https://github.com/FreedomIntelligence/HuatuoGPT-o1)、[Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) 与 [Synthea](https://github.com/synthetichealth/synthea)。均未引入权重、源码或数据。手工虚构用例便于精确构造年龄边界及冲突事件。
- 医学书目、年龄及地区限制见 [来源登记](SAFETY.md)。界面插画由项目内 SVG 代码绘制。

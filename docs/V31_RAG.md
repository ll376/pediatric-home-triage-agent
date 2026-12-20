# 儿科证据与检索评估

[文档和片段字段](../reports/sources.json) · [独立测试结果](../reports/rag.json) · [标签](../evaluation/rag_cases.txt)

22 个来源，39 条片段。V3 有 36 条，另依据澳大利亚皇家儿童医院的 [Cough](https://www.rch.org.au/clinicalguide/guideline_index/cough/)、[Abdominal pain](https://www.rch.org.au/clinicalguide/guideline_index/Abdominal_pain_-_acute/) 和 [Dehydration](https://www.rch.org.au/clinicalguide/guideline_index/Dehydration/) 自行整理访谈摘要。没有转载完整指南。每个哈希针对本地摘要内容。片段分配 A 至 O 检索主题，仅为导航，医院检查解读等集合仍不充分。

按儿童状态提取症状、缺项、读数及接触史，生成中文字符片段。SQLite FTS5 词项排名、字符余弦和 BGE-small-zh-v1.5 ONNX 语义分合并，加入匹配词和国内来源的排序权重。先检查适龄、有效状态及精确日龄限制。知识查询 API 可指定 region。规划阶段补充适龄必需项，冲突或检索失败时弃权。模型看到证据摘要并按行动编号选择，后端核对引用后执行。属于检索增强候选规划，报告为受控内容。

30 道独立手工工程题。Recall@5 95%，Precision@5 28.67%，MRR 0.9778，30/30 至少命中一条相关项，150 条返回中月龄越界 0、已标记过期命中 0。前五项漏掉 IMCI、HR、FLU_TEXT 各一次。标签较稀疏，每题仅 1 至 2 个指定答案。样本小，作者参与开发，不是独立临床评价。海外资料不等同地域错误。地域适用错误、最新版本、阈值适用性与实际表述支持率尚未逐条专业核验。

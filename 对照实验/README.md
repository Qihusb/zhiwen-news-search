# 知闻课程项目对照实验

- [新闻检索方法对照](retrieval_experiment/README.md)：现有 BM25、稠密向量及实验用混合检索的质量与耗时。
- [新闻综合回答模型对照](model_experiment/README.md)：本地 Qwen 与 DeepSeek Flash API 的回答效果和耗时。

两个实验复用相同冻结语料，但评价任务不同，结果不可直接混合。数据库快照被 Git 忽略，跨设备复现时需另行携带。实验没有改动应用检索、问答或前端代码。

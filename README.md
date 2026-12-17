# 共享单车需求分析与滚动预测

下载仓库 ZIP 并解压，双击 **dashboard.html**。所有数据内嵌，无需服务器。选择月份、工作日类型和模型，查看平均日曲线、误差排名及偏差最大的五个小时。导出 CSV 包含筛选后的全部小时及各模型预测。

![全季度分析界面](preview.png)

## 复现

在项目目录运行。实测环境为 Ubuntu 24.04、OpenJDK 17、Python 3.12，Spark 使用 local[4]。若主机名解析失败，可先执行 export SPARK_LOCAL_IP=127.0.0.1。

~~~bash
python3 -m pip install -r requirements.txt
python3 train.py
python3 check.py
python3 build.py
~~~

- train.py 核对数据摘要和主键，执行 Spark SQL 自连接、分组聚合与 Spark ML 训练。输出 run.json（样本数、特征重要度与耗时）和 predictions.json（按时间排序的逐小时预测）。保留 hour.csv 原始字节，避免改变哈希。
- check.py 仅用标准库重新查日历、核对全部测试键与真实值、复算上周同期基线及误差。metrics.json 的数组依次为 MAE、RMSE、R²、平均有符号误差（预测减实际）。peak 取工作日 7–9 时及 16–18 时，含端点。missing 指七天前对应小时无记录。
- build.py 把预测注入 template.html。仅复核已有结果时，后两步无需 Java 或 Spark。网页计算使用完整精度，展示时再取整。

## 实验设计

用 2011-01-01 至 2012-09-30 的 15,211 条记录训练，固定参数，在 2012 年第四季度逐日滚动预测 2,168 个有记录的小时。假定预测次日时已获得七天前的实际租借量。不能解释为在 9 月底一次性预测整个季度。未使用当时天气、当时用户分项或未来计数。

|方法|输入|MAE|RMSE|
|---|---|---:|---:|
|mean|按小时和工作日标志取训练均值|79.950|119.589|
|naive|上周同日同小时，缺失时用 mean|70.117|116.985|
|rf|小时、星期、工作日、节假日、月份、年份|98.629|143.948|
|slotRF|再加入小时 + 24 × 工作日标志|84.180|133.905|
|weekRF|再加入七天前同一小时用量，缺失记为 −1|67.076|107.827|

周滞后森林全季 MAE 最低，但 12 月上周同期更准（65.30 对 79.90）。模型采用固定种子；不同环境的分区与浮点运算可能影响结果。该数据反映全市已完成租借，不能直接定位缺车站点。

## 数据许可

H. Fanaee-T (2013). [Bike Sharing](https://doi.org/10.24432/C5W894). UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
[原始压缩包](https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip)中的 hour.csv 原样保留。预测、汇总、图表由本项目加工生成。

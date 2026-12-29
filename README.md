# AUSPEX 公司站运维源码

本仓库保存公司站专用的服务定义、登录辅助程序和迁移工具。产品和通用巡检代码在 [AUSPEX](https://github.com/stevemu4/auspex)。

## 版本核验

发布和线上热修时，将产品代码与对应运维改动分别推到两个仓库的 `main`，核对远端提交与实际部署的文件。发布记录存放在 `releases/<版本>/`，其中记录公司站健康接口版本、构建 ID、产品提交与任务文件的 SHA-256。公司运行数据、媒体、会话和凭据单独保管。

历史发布目录中的 `publish.py` 是对应构建的发布脚本，绑定当时的构建和回退基线。执行时还依赖本机授权的远程连接及公司构建产物。

查看 [2026 年 12 月 29 日品牌移除记录](./releases/company-20261229-retire-llc/README.md)、[2026 年 12 月 28 日磨砂档案柜发布记录](./releases/company-20261228-cabinet/README.md)、[2026 年 12 月 25 日研究版发布记录](./releases/company-20261225-research/README.md)、[2026 年 12 月 24 日蓝色版发布记录](./releases/company-20261224-blue/README.md)、[2026 年 12 月 22 日包材图鉴发布记录](./releases/company-20261222-packaging/README.md)、[2026 年 12 月 21 日公司站发布记录](./releases/company-20261221-round3/README.md) 和 [上一版核对记录](./releases/company-20261216-review-loop/README.md)。

发布核验使用下列命令，产品与运维仓库应检出本次已推送的提交。两个校验清单来自目标主机。

```sh
python3 verify-release.py <公司构建源码目录> <产品仓库目录> releases/<版本>
```

### 公司版核验补充（CO01、CO09）

核验使用已登记版本的源码、对应产品提交和实际构建产生的 `.next/BUILD_ID`。以运维仓 HEAD 中的发布记录为准。外部业务占位文件只校验存在性，必须另核公司数据集。在装入公司数据集的源码目录运行 `npm run test:datasets`，并按发布记录核对采集名单、下载表和索引，避免旧数据重新引入已移除品牌。离线回归用 `python3 test_verify.py <c11b40e 产品克隆>`，测试中的标记仅作合成输入。

回退前记录两个仓库的提交、当前与上一 BUILD_ID、独立采集程序与服务清单、定时器状态和在途任务。另存 PostgreSQL 一致性备份（含案卷、权限、计量与检查点）、采集 SQLite 一致性备份、媒体及索引、会话与配置、手工队列回执。凭据及会话只留在授权加密存储。隔离恢复时先停写并关闭外联，核对表计数、历史版本、抽样媒体、待处理任务和用量，再按同一发布记录核对 Web、独立任务与服务。正常代码回退保留新数据，发现结构不兼容先暂停并审批。跨版本恢复时逐项对账，不重放费用未知的请求。核验脚本不访问生产，也不证明备份能恢复。

## 第二轮 · AR-05、AR-07、CO09

离线工具只读取两个干净 Git 工作树、产品构建目录和独立恢复副本。它不连接服务、不切换流量，也不恢复数据库。普通用户只看到本次构建短标识，完整映射留在受控运维目录。使用本地已核对的构建和回读值执行。

```sh
python3 -B test_recovery.py -v
python3 -B recovery_manifest.py PRODUCT OPS OFFLINE_COPY --ping BUILD_ID > ../receipt.json
python3 -B recovery_manifest.py PRODUCT OPS RESTORED_COPY --ping BUILD_ID --verify ../receipt.json
```

产品构建前将 AUSPEX_BUILD_REVISION 设为产品提交的前 12 位、短横线和随机的 12 位十六进制数。无既定映射的旧构建仅在演练中显式加 --legacy，并标记 legacy-unbound。清单比对涵盖采集器、新闻任务、服务单元、数据库版本、业务资产、图册和待投递数。保留清单在可信独立位置，摘要只能校验差异。不要把配置密钥、账号会话或包含私人路径的清单加入仓库。

恢复副本采用 recovery_manifest.py 的 REQUIRED 布局，文件由授权运维方从同一停写点取得。postgres.snapshot 是外部一致性快照，xhs.sqlite 必须来自 SQLite 备份接口或完整关闭后的单文件。图册示例文件名为 gallery/image.png，正式清单还须覆盖全部图册及头像原件。文件扫描只适用于已隔离、静止的副本。脚本检查 SQLite 完整性及目录摘要，不替代 PG 业务校验、媒体与索引逐条核验、权限或账本对账。

回退时暂停任务接单，保存当前新增的不可变数据。按同一组回执检查 Web、采集进程、队列检查点、计量和服务单元。先离线交叉回放新旧端，再确认兼容性及待核作者的隔离，防止回退旧采集器后向外投递。不得自动重放未知计费请求。真实回退需要单独审批。

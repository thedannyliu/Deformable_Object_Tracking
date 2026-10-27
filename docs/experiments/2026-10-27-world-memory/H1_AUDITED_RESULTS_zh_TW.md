# E4／E5獨立重算與H1結果

兩類全部E4 validation／test與主E5 caches已獨立重算。H1的兩個primary contrasts採原凍結規則：validation選控制、training seeds先在source內平均，再對100個獨立test sources作10,000次bootstrap／sign-permutation，跨兩類Holm校正。

| 類別 | Bank減validation所選控制 | 95% CI | Holm p |
|---|---:|---|---:|
| rigid | +0.424192 | [+0.407310, +0.440533] | 0.000200 |
| rope | +0.198218 | [+0.195325, +0.201193] | 0.000200 |

差值為方法減控制，正值代表bank probe較差。結論限於這些凍結readout／訓練budget與資料；不證明任何讀出器都不可能成功，也不把失準單獨歸因於memory capacity。

E4核對所有位置／visibility／影像視窗、缺失預測分母、source／model／probe hashes與split。E5重算物理EPE、recipient／donor誤差、reference-domain讀出、物理A/B差距、sham／full-swap逐值一致與bank71距離。未保存的bank31／49未由本CPU工作獨立重建，介入定義另以已執行frozen code與其assertions為證。

這不是E0–E6整體完成；E6、H2／H3及延伸仍分開驗收。

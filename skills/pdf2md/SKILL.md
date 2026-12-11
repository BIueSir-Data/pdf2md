---
name: pdf2md
description: 把 PDF 转成省 token 的 Markdown 再读，而不是把 PDF 当图片喂给模型。用户给了 PDF/论文/白皮书路径要你阅读、总结、检索或对比时先用它：一条命令产出全文 md、略读版和按需片段，token 只要图片方案的 7~14%。
allowed-tools:
  - Bash
  - Read
  - Glob
  - Grep
metadata:
  trigger: 需要读取 PDF 内容；文档很长要先判断值不值得读；要在大批 PDF 里检索
  source: https://github.com/BIueSir-Data/pdf2md
  revision: "2026-12-11"
---

# pdf2md

## 先做一件事：不要直接读 PDF 的图

把 PDF 渲染成图片喂给模型是最贵的读法。26 页论文 ≈ 64k token；同样的内容转成 Markdown ≈ 18.9k；先读略读版只要 3k。

**所以：拿到 PDF 路径，先转，再读转换结果。** 不要用 Read 工具直接打开 PDF。

## 工作流

### 1. 侦察（可选，多文件时必做）

```bash
pdf2md info "<文件或目录>"
```

输出每份 PDF 的页数、字符数、估计 token、图片占比。两个用途：

- 判断总量：读完这批要多少 token，值不值得全读。
- 看 `[scan?]` 标记：标了的文件没有文字层，本工具转不出内容，见下面「扫描件」。

### 2. 转换（默认用 --slim）

```bash
pdf2md md "<文件>" --slim -o <输出目录>
pdf2md batch "<目录>" --slim -o <输出目录>
```

`--slim` 一次产出三件套：

| 产物 | 大小 | 什么时候读 |
|---|---|---|
| `<名字>.digest.md` | ~5% 图片成本 | **永远先读这个**，判断文档值不值得读 |
| `<名字>.md` | ~19% 图片成本 | 要精读全文时 |
| `<名字>_chunks/` | 每块 2~4k | 只读某一章时 |
| `index.md` | 几百 token | 先看这个了解产物和各自成本 |

### 3. 按需读

**正确顺序**：`index.md` → `.digest.md` → 需要的那个 chunk。

要定位具体内容，用 Grep 搜 `.md` 文件，不要通读：

```bash
# 找提到某个概念的章节
grep -n "bipartite matching" <输出>/*.md
```

## 参数

| 参数 | 作用 |
|---|---|
| `--slim` | = `--drop-refs --digest --chunk --toc --package`，推荐 |
| `--drop-refs` | 砍参考文献（论文常占 10~40%），保留其后的附录 |
| `--pages 1-20` | 只转前 20 页 |
| `--budget N` | 每块 token 预算，默认 8000 |
| `--no-clean` | 保留页眉页脚页码（一般不要） |
| `--no-fallback` | 布局器丢内容时不要回退纯文本（一般不要） |
| `--force` | 覆盖已存在产物 |
| `text` 子命令 | 只抽纯文本，最快，无结构 |

## 识别「转换质量下降」

输出表格的 `engine` 列要看一下：

- `pymupdf4llm` —— 正常，结构化输出，可放心用。
- `fallback-pymupdf (...)` —— 布局器失败或丢内容，已自动回退成纯文本。
  **内容完整但没有标题层级**，Grep 和读取都不受影响，但别再声称拿到了结构化 Markdown。

## 扫描件

`info` 里标了 `[scan?]` 的文件没有可用文字层，`md` 会产出近乎空文件。这时：

1. 直接告诉用户这是扫描件，本工具转不了。
2. 需要内容就改用 OCR 工具（MinerU：`pip install -U "mineru[all]"`，然后 `mineru -p in.pdf -o out`）。
3. 不要假装读到了内容。

## 纪律

- **别读转换后的全文就为了找一句话。** 先 digest，再 Grep 定位，只读命中段落。
- **报告里引用 token 数时**，用工具输出的数字，不要自己估。
- 产物目录由用户或你指定；不要写到用户没同意的地方。
- 转换失败或产出为空时如实说明，不要用「大致内容」编造。

## 安装（用户没装时才需要）

```bash
pip install pdf2md-tokens
```

需要 **Python 3.11+**（依赖的 pymupdf 2.x 不支持 3.10）。

装完 `pdf2md --version` 验证。若命令不存在，用 `python -m pdf2md.cli` 代替。

在本 skill 目录里可以直接用仓库源码跑，不必先安装：

```bash
python "<本 skill 目录>/scripts/run.py" --help
```

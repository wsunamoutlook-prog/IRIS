Physical Review D 论文工作模板
创建日期：2026-10-23

标题
Amplitude-First AI: An Agent Framework for Dark Matter Searches

这是使用 APS REVTeX 4.2 编写的项目专用模板，不是 APS 官方模板的原样副本。
正文为待写占位，章节安排可随论文内容调整。

文件
main.tex          主文档；题目、作者、摘要、章节、附录及图表用法示例。
references.bib    参考文献数据库，目前只包含注释形式的条目格式。
README.txt        本说明。

使用方法
1. 在 Codex 中打开项目文件夹可编辑源文件并查看 PDF 预览。
2. 在 Overleaf 新建项目并上传 ZIP，主文档设为 main.tex，编译器选 pdfLaTeX。
3. 文档类为 revtex4-2，期刊选项为 aps,prd。
4. 默认 reprint 为期刊式双栏；改为 preprint 可使用单栏草稿样式。
5. 作者暂沿用已有技术笔记中的 Wenrong Sun；请确认完整作者顺序、单位和邮箱。
6. 替换所有 [To be written: ...] 及 Affiliation to be completed 占位。
7. 在 references.bib 中加入核验过的文献，用 \cite{key} 引用，然后取消 main.tex
   末尾 \bibliographystyle{apsrev4-2} 和 \bibliography{references} 的注释。
8. 图片可放入 images/；单栏图使用 \columnwidth，跨栏图使用 figure* 和 \textwidth。

章节骨架
I.   Introduction
II.  Amplitude-first framework
III. AI agent and search strategy
IV.  Data and statistical analysis
V.   Validation and benchmarks
VI.  Results
VII. Discussion and conclusions
另含 Data availability、Acknowledgments 及两个附录。

本地编译（如已安装 TeX Live / MacTeX）
无文献时：pdflatex main.tex，连续运行两次。
启用文献后：pdflatex main.tex -> bibtex main -> pdflatex main.tex -> pdflatex main.tex。
Overleaf 通常自动完成这些步骤。

官方格式依据（2026-10-23 核对）
PRD 作者指南：https://journals.aps.org/prd/authors
REVTeX：https://journals.aps.org/revtex
格式选项说明：https://journals.aps.org/revtex/revtex-faq

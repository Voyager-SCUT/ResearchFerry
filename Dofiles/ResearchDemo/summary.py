import json,csv,os
from pathlib import Path
base=Path(os.environ["RUNNER_TEMP"])/"downloaded"
cfg=json.loads((base/'Raw_data/parameters.json').read_text())
with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as s:
    print(f"## ResearchDemo · 两期家庭储蓄模拟 · β = {cfg['baseline']} → {cfg['beta']}",file=s)
    print('相同的 20 户家庭与 6 个情景，合计 120 组配对。',file=s)
    print('\n| 指标 | 基准 | 调整后 | 差额 |\n|---|---:|---:|---:|',file=s)
    with (base/'Tables/comparison.csv').open() as f:
        for row,name in zip(csv.DictReader(f),['工作期储蓄','工作期消费','退休期消费','养老金对储蓄的斜率']):
            values=[float(row[k]) for k in ('before','after','change')]
            print('| {} | {:.6f} | {:.6f} | {:+.6f} |'.format(name,*values),file=s)
    files=[("EXCEL","Excel"),("CN","中文 PDF"),("EN","English PDF"),("PNGCN","中文 PNG"),("PNGEN","English PNG"),("DOWNLOAD","完整结果包")]
    print("\n" + " · ".join(f"[{name}]({os.environ[key]})" for key,name in files if os.getenv(key)),file=s)
    info=json.loads((base/'Tables/figure_audit.json').read_text())
    print(f"\n图表优先规范为 {info['document']}。当前是 Matplotlib 双语预览，字体为 {' 和 '.join(info['fonts'])}。PDF 为矢量，PNG 为 600 DPI。尚未按 V1 原文验收，未生成原生 MATLAB FIG。",file=s)
    print('\n合成样本仅作计算验证。Stata 仅提供数据与脚本。',file=s)

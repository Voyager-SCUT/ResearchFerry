"""Matched changes from the two independent Octave runs."""
from paths import DATA, TABLES
import os
import numpy as np
import pandas as pd
ITEMS = ["saving", "young", "old"]
LABEL = {
    "CN": ["工作期储蓄", "工作期消费", "退休期消费", "养老金对储蓄的边际影响"],
    "EN": ["Working-age saving", "Working-age consumption", "Retirement consumption",
           "Saving slope with respect to pension"],
}


def report(a,b,ta,tb,cfg):
    keys=["id","scenario","income","pension"]
    pd.testing.assert_frame_equal(a[keys],b[keys],check_exact=True)
    pairs=a[keys].copy()
    for col in ITEMS:
        pairs[col+"_0"]=a[col]
        pairs[col+"_1"]=b[col]
        pairs["delta_"+col]=b[col]-a[col]
    R=cfg["gross_return"]
    expected=(a.income+a.pension/R)*(1/(1+cfg["baseline"])-1/(1+cfg["beta"]))
    np.testing.assert_allclose(pairs.delta_saving,expected,rtol=0,atol=2e-5)
    np.testing.assert_allclose(pairs.delta_young,-pairs.delta_saving,rtol=0,atol=1e-10)
    np.testing.assert_allclose(pairs.delta_old,R*pairs.delta_saving,rtol=0,atol=1e-10)
    vals=lambda panel,tab: [*panel[ITEMS].mean(),tab.slope.iloc[0]]
    summary=pd.DataFrame(dict(metric=ITEMS+["slope"],before=vals(a,ta),after=vals(b,tb)))
    summary["change"]=summary.after-summary.before
    summary["pct_magnitude"]=abs(summary.after)/abs(summary.before)-1
    summary.to_csv(TABLES/"comparison.csv",index=False)
    pairs.to_csv(DATA/"matched.csv",index=False)
    print("MATCHED RESULTS")
    print(summary.to_string(index=False,float_format=lambda x: f"{x:.10f}"))
    print("PAIR CHECK",len(pairs),int((pairs.delta_saving>0).sum()),
          pairs.delta_saving.min(),pairs.delta_saving.max())
    export_results(a,b,ta,tb,cfg,summary,pairs,TABLES)

def export_results(a,b,ta,tb,cfg,summary,pairs,folder):
    """Extend the project's existing results.xlsx export with paired estimates."""
    from copy import copy
    from openpyxl.styles import Side, Border
    rule = Side(style='medium', color='000000')
    thin = Side(style='thin', color='000000')
    # Keep both raw panels in the original machine-readable sheet layout.
    with pd.ExcelWriter(folder/"results.xlsx", engine="openpyxl") as w:
        for lang in LABEL:
            cn=lang=="CN"
            tt=lambda c,e: c if cn else e
            data=summary.copy()
            data["metric"]=LABEL[lang]
            data.columns=[tt("指标","Measure"),f"β = {cfg['baseline']}",
                          f"β = {cfg['beta']}",tt("差额","Change"),tt("绝对值增幅","Change in |x|")]
            data.to_excel(w,sheet_name=lang,index=False,startrow=5,startcol=1)
            ws=w.sheets[lang]
            ws.sheet_view.showGridLines=False
            ws.freeze_panes="C7"
            for c,width in zip("ABCDEF",[2,42,18,18,18,20]):
                ws.column_dimensions[c].width=width
            def line(row,message):
                ws.merge_cells(start_row=row,start_column=2,end_row=row,end_column=6)
                ws.cell(row,2,message)
            line(2,tt("贴现因子与家庭储蓄","Discounting and household saving"))
            line(3,tt("CN  ·  两期家庭储蓄模型 · 合成案例","EN  ·  Two-period saving model · Synthetic example"))
            line(4,tt("20 户 × 6 个情景，等权模拟。金额以模型单位表示。利率 ",
                      "20 households × 6 scenarios, equally weighted. Model units. Interest rate ")+f"{(cfg['gross_return']-1)*100:.8g}%")
            line(12,tt("养老金对储蓄的边际影响","Marginal change in saving per unit of pension"))
            slopes=pd.DataFrame({"method":ta.method,"before":ta.slope,"after":tb.slope})
            slopes["delta"]=slopes.after-slopes.before
            if cn:
                slopes["method"]=["解析解","普通最小二乘","家庭固定效应"]
            slopes.columns=[tt("计算方法","Method"),data.columns[1],data.columns[2],data.columns[3]]
            slopes.to_excel(w,sheet_name=lang,index=False,startrow=12,startcol=1)
            line(18,tt("差额为调整后减基准。最后一列比较绝对值，负值表示幅度缩小。",
                       "Change equals adjusted minus baseline. The last column tracks the percentage change in magnitude."))
            line(19,tt("合成样本仅用于数值检验。各情景范围见 Matched，每行对应一个家庭和一个情景。",
                       "Synthetic model output. Matched contains one row per household and scenario."))
            line(20,tt("数据来自 Dofiles/model.m 的两组独立求解。代码版本 ","Two independent runs of Dofiles/model.m. Commit ")+os.environ.get("GITHUB_SHA","local")[:10])
            for row in range(2,21):
                ws.row_dimensions[row].height=26 if row==2 else 20
                for col in range(2,7):
                    x=ws.cell(row,col)
                    if x.value is None:
                        continue
                    font=copy(x.font)
                    font.name="SimSun" if cn and col==2 else "Times New Roman"
                    font.size=12 if row==2 else 10
                    font.bold=row in (2,6,12,13)
                    font.color="000000"
                    x.font=font
                    if row in (6,13):
                        x.border=Border(top=rule,bottom=thin)
                    elif row in (10,16):
                        x.border=Border(bottom=rule)
                    else:
                        x.border=Border()
                    al=copy(x.alignment)
                    al.horizontal="center" if row in (2,12) else ("left" if col==2 else "right")
                    al.vertical="center"
                    x.alignment=al
                    if col>2 and row in (7,8,9,10,14,15,16):
                        x.number_format=('0.000%;-0.000%;0.000%' if col==6 else '0.0000;-0.0000;0.0000')
            ws.sheet_properties.pageSetUpPr.fitToPage=True
            ws.page_setup.orientation='landscape'
            ws.page_setup.fitToWidth=1
            ws.page_setup.fitToHeight=1
            ws.print_area='B2:F20'
        for tab,df in [("Estimates",tb),("Synthetic",b),("BaselineEstimates",ta),("Baseline",a),("Matched",pairs)]:
            df.to_excel(w,sheet_name=tab,index=False)
            ws=w.sheets[tab]
            ws.freeze_panes="C2" if df.shape[1]>2 else "B2"
            ws.auto_filter.ref=ws.dimensions
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width=19
                for cell in col[1:]:
                    if type(cell.value) is float:
                        cell.number_format="0.00000000"
    for lang in LABEL:
        back=pd.read_excel(folder/"results.xlsx",sheet_name=lang,header=None)
        np.testing.assert_allclose(back.iloc[6:10,2:6].astype(float),summary.iloc[:,1:],rtol=0,atol=1e-10)

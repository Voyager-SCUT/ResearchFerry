"""Rebuild the synthetic example from retained data. No solving or estimation."""
import os
import warnings
import json
from paths import DATA, FIGURES, TABLES, TEMP, POLICY, prepare

prepare()
os.environ.setdefault("MPLCONFIGDIR", str(TEMP / "matplotlib"))
import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt, font_manager
from matplotlib.ticker import MaxNLocator
import numpy as np
import pandas as pd

warnings.filterwarnings("error", message="Glyph .* missing.*")
fonts = {f.name for f in font_manager.fontManager.ttflist}
latin = next(name for name in ("Times New Roman", "Liberation Serif", "DejaVu Serif") if name in fonts)
chinese = next((name for name in ("SimSun", "宋体", "AR PL UMing CN", "AR PL UMing HK",
                                   "AR PL UMing TW", "WenQuanYi Zen Hei") if name in fonts), None)
if chinese is None:
    raise RuntimeError("No supported Chinese TrueType font. Install fonts-arphic-uming "
                       "on Ubuntu and refresh the font cache before rerunning ResearchDemo.")
mpl.rcParams.update({
    "font.family": latin, "font.size": 8, "axes.labelsize": 9, "legend.fontsize": 8,
    "pdf.fonttype": 42, "mathtext.fontset": "stix", "axes.linewidth": .6,
    "axes.axisbelow": True, "axes.grid": True, "grid.linewidth": .4, "grid.color": ".88",
    "xtick.direction": "in", "ytick.direction": "in", "figure.facecolor": "white",
    "savefig.facecolor": "white", "legend.frameon": False,
})


def decimals(values):
    values = np.asarray(values)
    for n in range(14):
        rounded = np.round(values, n)
        if np.all((rounded == 0) == (values == 0)) and np.allclose(values, rounded, rtol=1e-13, atol=1e-15):
            return ["0" if x == 0 else f"{x:.{n}f}".replace("-", "−") for x in rounded]
    raise ValueError("Check tick precision")


def finish(fig, dest):
    for ax in fig.axes:
        lo, hi = ax.get_ylim()
        ticks = [v for v in ax.get_yticks() if lo <= v <= hi]
        ax.set_yticks(ticks, labels=decimals(ticks))
        ax.set_ylim(lo, hi)
    fig.canvas.draw()
    b = fig.get_tightbbox(fig.canvas.get_renderer())
    w,h = fig.get_size_inches()
    if b.x0 < -.001 or b.y0 < -.001 or b.x1 > w+.001 or b.y1 > h+.001:
        raise ValueError(f"Plot outside page: {dest} {b.bounds} frame={w,h}")
    geometry = [(list(ax.get_xlim()),list(ax.get_ylim()),list(ax.get_xticks()),list(ax.get_yticks()),
                 list(ax.get_position().bounds),
                 [(line.get_xdata().tolist(),line.get_ydata().tolist(),line.get_linestyle(),line.get_marker())
                  for line in ax.lines if hasattr(line.get_xdata(), "tolist")],
                 [p.get_height() for p in ax.patches],
                 [[path.vertices.tolist() for path in obj.get_paths()] for obj in ax.collections])
                for ax in fig.axes]
    fig.savefig(dest.with_suffix(".pdf"), metadata={"Creator": "ResearchDemo / Matplotlib preview"})
    fig.savefig(dest.with_suffix(".png"), dpi=POLICY["png_dpi"])
    plt.close(fig)
    return geometry


def draw(edition, panel, matched, means):
    cn = edition == "CN_BW"
    colors = ["black"]*3 if cn else ["#0072B2", "#D55E00", "#009E73"]
    face = chinese if cn else latin
    t = lambda a,b: a if cn else b
    directory = FIGURES / edition
    fig1, fig2 = [directory/name for name in POLICY["figures"]]
    fig = plt.figure(figsize=(11.5/2.54,7.7/2.54))
    ax = fig.add_axes([.15,.30,.81,.65])
    for i,(hh,style) in enumerate(zip([1,10,20],["-o","--s","-.^"])):
        group = panel[panel.id==hh].sort_values("pension")
        assert len(group)==6 and group.income.nunique()==1
        ax.plot(group.pension, group.saving, style, color=colors[i], lw=.95, ms=3.5,
                mfc="white", label=rf"$Y$ = {group.income.iloc[0]:g}")
    ax.set_xlabel(t("退休期养老金（模型单位）","Retirement pension (model units)"), fontname=face)
    ax.set_ylabel(t("工作期储蓄（模型单位）","Working-age saving (model units)"), fontname=face)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=6))
    ax.margins(.045,.07)
    fig.legend(loc="lower center",ncol=3,bbox_to_anchor=(.55,.005))
    first = finish(fig, fig1)

    fig = plt.figure(figsize=(12.5/2.54,7/2.54))
    left = fig.add_axes([.113,.34,.382,.60])
    right = fig.add_axes([.635,.34,.333,.60])
    vals = means.change.iloc[:3].to_numpy()
    span = max(abs(vals).max()*1.40,.001)
    labels = t(["储蓄","工作期\n消费","退休期\n消费"], ["Saving", "Working-age\nconsumption", "Retirement\nconsumption"])
    bars = left.bar(range(3),vals,width=.58,edgecolor="black",linewidth=.5,
                    color=["white" if cn else colors[0] if v>=0 else colors[1] for v in vals])
    for bar,v in zip(bars,vals):
        if cn:
            bar.set_facecolor(".35" if v>=0 else ".84")
    left.axhline(0,color=".25",lw=.6)
    left.set_xlim(-.55,2.55)
    left.set_ylim(-span,span)
    left.yaxis.set_major_locator(MaxNLocator(nbins=5,steps=[1,2,5,10]))
    left.set_xticks(range(3),labels,fontname=face)
    left.tick_params(axis="x",length=0,labelsize=7.6)
    fig.canvas.draw()
    labels = [t.get_window_extent() for t in left.get_xticklabels()]
    assert all(a.x1 < b.x0 for a,b in zip(labels,labels[1:])), "Overlapping tick labels"
    left.set_ylabel(t("均值变化（模型单位）","Mean change (model units)"),fontname=face)
    for i,v in enumerate(vals):
        left.text(i,v+(.055 if v>=0 else -.055)*span, f"{v:+.3f}".replace("-","−"),
                  ha="center", va="bottom" if v>=0 else "top",fontsize=8)
    grp = matched.groupby("income").delta_saving.agg(["min","mean","max"])
    x = grp.index.to_numpy()
    band = right.fill_between(x,grp["min"],grp["max"],color=".84" if cn else "#C6E0F0",
                              label=t("六种情景范围","Scenario range"))
    line, = right.plot(x,grp["mean"],lw=1,color=colors[0],label=t("情景均值","Scenario mean"))
    right.set_xlim(80,122)
    right.set_xticks([82,90,100,110,120])
    right.yaxis.set_major_locator(MaxNLocator(nbins=5))
    right.set_ylabel(t("储蓄变化（模型单位）","Saving change (model units)"), fontname=face)
    right.set_xlabel(t("工作期收入（模型单位）","Income (model units)"),fontname=face)
    fig.text(.295,.142,t("（a）家庭平均变化","(a) Mean changes"),ha="center",fontname=face,fontsize=9)
    fig.text(.80,.142,t("（b）不同收入家庭","(b) By income"),ha="center",fontname=face,fontsize=9)
    fig.legend(handles=[line,band],loc="lower center",ncol=2,bbox_to_anchor=(.5,-.002),
               prop={"family":face,"size":8})
    return first, finish(fig, fig2)


if __name__ == "__main__":
    assert decimals([0,.1,.23]) == ["0","0.10","0.23"]
    panel = pd.read_csv(DATA/"panel.csv")
    matched = pd.read_csv(DATA/"matched.csv")
    assert len(panel)==len(matched)==120
    means = pd.read_csv(TABLES/"comparison.csv")
    assert list(means.metric)==["saving","young","old","slope"]
    for var in ("saving","young","old"):
        np.testing.assert_allclose(matched["delta_"+var].mean(),means.loc[means.metric==var,"change"].item(),
                                   rtol=0,atol=1e-10)
        np.testing.assert_array_equal(panel[var], matched[var+"_1"])
    cn, en = [draw(lang,panel,matched,means) for lang in POLICY["editions"]]
    assert cn == en, "Chinese and English plots have different data, scales or layouts"
    version = POLICY["default"]
    info = dict(preferred=version,document=POLICY["documents"][version],engine="Matplotlib",
                status="preview",fonts=[chinese,latin],pdf="vector",png_dpi=POLICY["png_dpi"],
                matched_plot_geometry=True,native_matlab=False)
    (TABLES/"figure_audit.json").write_text(json.dumps(info,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(info)

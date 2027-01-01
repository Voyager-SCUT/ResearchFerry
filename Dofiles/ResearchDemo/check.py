import numpy as np, pandas as pd, statsmodels.api as sm
from linearmodels.panel import PanelOLS
from paths import DATA, TABLES, prepare
from verify_environment import CFG
from comparison import report

def estimate(suffix, b, R):
    d=pd.read_csv(DATA/suffix/"octave_rows.csv",header=None,names="id scenario income pension saving young old".split())
    assert d.shape==(120,7) and not d.duplicated(["id","scenario"]).any()
    truth=-1/(R*(1+b))
    np.testing.assert_allclose(d.saving,(b*d.income-d.pension/R)/(1+b),atol=1e-5,rtol=0)
    ols=sm.OLS(d.saving,sm.add_constant(d[["income","pension"]])).fit()
    fe=PanelOLS.from_formula("saving ~ 1 + pension + EntityEffects",d.set_index(["id","scenario"])).fit()
    v=[truth,ols.params["pension"],fe.params["pension"]]
    np.testing.assert_allclose(v,truth,atol=1e-6,rtol=0)
    tab=pd.DataFrame({"method":["Analytical","OLS","Household FE"],"slope":v})
    print(tab.to_string(index=False))
    tab.to_csv(TABLES/suffix/"estimates.csv",index=False)
    d.to_csv(DATA/suffix/"panel.csv",index=False)
    return d,tab


prepare()
R = CFG["gross_return"]
ref, ref_tab = estimate("baseline", CFG["baseline"], R)
d, tab = estimate("", CFG["beta"], R)
report(ref, d, ref_tab, tab, CFG)

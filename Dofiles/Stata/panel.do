* Deterministic demonstration panel matching build_demo.py. Run in an empty directory.
version 14.0
set more off
preserve
clear
quietly set obs 120
generate int household = floor((_n - 1)/4) + 1
generate byte period = mod(_n - 1, 4) + 1
generate double pension = 10 + household + 2*period + mod(household*period, 5)
generate double saving = 24 + household*3/4 - pension*3/8 + (mod(7*household + 3*period, 11) - 5)/8
isid household period
assert inrange(household, 1, 30) & inrange(period, 1, 4)
assert !missing(pension, saving)
xtset household period
by household: assert _N == 4

tempname slope intercept within obs groups output
regress saving pension
assert e(N) == 120 & e(rank) == 2
scalar `slope' = _b[pension]
scalar `intercept' = _b[_cons]
assert abs(`slope' - 0.3185284150156413) < 1e-10
assert abs(`intercept' - 13.084284845324992) < 1e-10

xtreg saving pension, fe
assert e(N) == 120 & e(N_g) == 30
scalar `obs' = e(N)
scalar `groups' = e(N_g)
scalar `within' = _b[pension]
assert abs(`within' + 0.3753472222222222) < 1e-10
restore

* Write only named aggregate values. No user or license information.
file open `output' using "native.csv", write text
file write `output' "metric,value" _n
file write `output' "version," %8.2f (c(stata_version)) _n
file write `output' "n," %6.0f (`obs') _n
file write `output' "groups," %6.0f (`groups') _n
file write `output' "ols," %22.15f (`slope') _n
file write `output' "intercept," %22.15f (`intercept') _n
file write `output' "fe," %22.15f (`within') _n
file write `output' "status,STATA_COMPLETE" _n
file close `output'
display "STATA_COMPLETE"

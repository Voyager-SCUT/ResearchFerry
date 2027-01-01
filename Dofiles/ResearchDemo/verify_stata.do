* Run from the project root with licensed Stata in a fresh session.
version 14
capture mkdir "Temp_files"
log using "Temp_files/verify_stata.log", text name(democheck) replace
capture noisily do "Dofiles/verify_stata_baseline.do"
local rc = _rc
if `rc' == 0 {
    capture noisily do "Dofiles/verify_stata_adjusted.do"
    local rc = _rc
}
log close democheck
if `rc' != 0 exit `rc'

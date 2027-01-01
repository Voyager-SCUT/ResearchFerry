function metrics = panel_check(outdir, expected)
% Rebuild the synthetic 30 x 4 panel and test pooled and within slopes.
% Use a new output directory for every run. No network or input data needed.
if nargin < 1, outdir = tempname; end
if nargin < 2, expected = ''; end
engine = 'MATLAB';
if exist('OCTAVE_VERSION','builtin'), engine = 'Octave'; end
assert(isempty(expected) || strcmp(engine,expected),'Unexpected interpreter');
assert(exist(outdir,'file') == 0, 'Use a fresh directory');
h = kron((1:30)',ones(4,1));
t = repmat((1:4)',30,1);
x = 10 + h + 2*t + mod(h.*t,5);
y = 24 + h*3/4 - x*3/8 + (mod(7*h + 3*t,11)-5)/8;
group = double(bsxfun(@eq,h,1:30));
assert(all(sum(group,1)==4) && size(unique([h,t],'rows'),1)==120);
ols = [ones(size(h)),x]\y;
fe = [group,x]\y;
ref = [3011479/230160, 9775/30688, -1081/2880];
b = [ols(1),ols(2),fe(end)];
assert(all(isfinite(b)) && max(abs(b-ref)) < 1e-10, 'Reference mismatch');
metrics = struct('engine',engine,'n',numel(h),'groups',size(group,2), ...
                 'intercept',b(1),'ols',b(2),'fe',b(3));
[ok,msg] = mkdir(outdir);
assert(ok && isempty(msg),'Could not create new output directory');
path = fullfile(outdir,'results.csv');
fid = fopen(path,'wt');
assert(fid >= 0, 'Could not open result');
fprintf(fid,'engine,n,groups,intercept,ols,fe\n');
fprintf(fid,'%s,120,30,%.17g,%.17g,%.17g\n',engine,b(1),b(2),b(3));
assert(fclose(fid)==0,'Could not write result');
fid = fopen(path,'rt');
assert(fid>=0);
fgetl(fid);
row = textscan(fid,'%s%f%f%f%f%f',1,'Delimiter',',');
fclose(fid);
assert(strcmp(row{1}{1},engine) && row{2}==120 && row{3}==30 && ...
       max(abs([row{4:6}]-ref))<1e-10,'Saved values mismatch');
fprintf('PANEL_M_VERIFIED %s n=120 groups=30 OLS=%.15g FE=%.15g\n',engine,b(2),b(3));
end

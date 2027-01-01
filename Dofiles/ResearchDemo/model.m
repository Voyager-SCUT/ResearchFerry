% Solve both discount factors for the same 20 households and six scenarios.
root = fileparts(fileparts(mfilename('fullpath')));
cfg = jsondecode(fileread(fullfile(root,'Raw_data','parameters.json')));
R = cfg.gross_return;
betas = [cfg.baseline, cfg.beta];
inputs = fullfile(root,'Working_data');
destinations = {fullfile(inputs,'baseline'), inputs};
for k = 1:2
  beta = betas(k);
  assert(beta > 0 && R > 0);
  folder = destinations{k};
  if ~exist(folder, 'dir'), mkdir(folder); end
  rows = zeros(120,7);
  for i = 1:20
    for t = 1:6
      y = 80 + 2*i;
      p = 5*t + mod(i*t,7);
      [s, ~, flag] = fminbnd(@(x) -log(y-x)-beta*log(R*x+p),0,y-1e-6,optimset('TolX',1e-9));
      assert(flag == 1 && s > 0 && s < y);
      assert(abs(1/(y-s)-beta*R/(R*s+p)) < 1e-7);
      rows((i-1)*6+t,:) = [i,t,y,p,s,y-s,R*s+p];
    end
  end
  dlmwrite(fullfile(folder,'octave_rows.csv'),rows,'precision','%.15g');
  fprintf('Octave beta=%.4f mean saving=%.10f\n',beta,mean(rows(:,5)));
end

// Pinned upstream EFT2024 export. No overrides of NEST yield/fluctuation code.
#include "NEST.hh"
#include "LZ_WS2024.hh"
#include "RandomGen.hh"
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <algorithm>
#include <cmath>

double alpha(const NEST::YieldResult& y,NEST::NESTcalc& c,LZ_Detector_2024& d,
             const std::vector<double>& w) {
 double nq=y.PhotonYield+y.ElectronYield,f=y.ElectricField;
 if(nq>1e4||f>4e3||f<50.)return 0.;
 if(y.Lindhard<1.)return w[5];
 double e=1e-3*c.WorkFunction(2.9,d.get_molarMass(),true).Wq_eV*nq;
 return (1.39+4.*exp(-f/225.)*(1.-exp(-e/7.7)))/(1.+exp((e-26.7)/6.4))
        +22.1*exp(-e/54.)*exp(-sqrt(f/71.))/(1.+exp(-(e-26.7)/6.4));
}

int main(int argc,char**argv){try{
 if(argc!=4)throw std::runtime_error("mode seed draws");
 std::string mode=argv[1];int draws=std::stoi(argv[3]);
 if(mode!="parameters"&&mode!="mc"&&mode!="band")throw std::runtime_error("mode");
 if(draws<0||draws>1000000)throw std::runtime_error("bounded draws");
 RandomGen::rndm()->SetSeed(std::stoul(argv[2]));
 LZ_Detector_2024 d;d.SetEFT2024Configuration();d.set_OldW13eV(true);NEST::NESTcalc c(&d);
 auto nr=d.get_henr_nr_yield_params(),er=d.get_henr_er_yield_params(),w=d.get_henr_nr_er_width_params();
 std::cout<<std::setprecision(17);
 if(mode=="parameters")std::cout<<"kind,energy_keV,photons,electrons,ions,q_var,i_var,cov_qi,rec_var,skew\n";
 if(mode=="mc")std::cout<<"kind,energy_keV,xbin,ybin,count,draws\n";
 if(mode=="band")std::cout<<"kind,energy_keV,S1c,S2c,rawS2\n";
 auto g2=c.CalculateG2(0);double vd=c.SetDriftVelocity(d.get_T_Kelvin(),2.9,97.,d.get_p_bar());
 std::cerr<<"public_g2="<<g2[3]<<" drift_velocity="<<vd<<"\n";
 std::string kind;double e;
 while(std::cin>>kind>>e){
  if(e<1||e>(kind=="NR"?700:200))throw std::runtime_error("energy outside grid");
  if(kind!="ER"&&kind!="NR")throw std::runtime_error("kind");
  auto y=kind=="NR"?c.GetYieldNR(e,2.9,97.,131.,nr):c.GetYieldBetaGR(e,2.9,97.,er,1.);
  double nq=y.PhotonYield+y.ElectronYield,af=1/(1+y.ExcitonRatio),ni=nq*af,p=y.ElectronYield/ni;
  if(p<=0||p>=1||y.ExcitonRatio<0)throw std::runtime_error("partition unsupported");
  double vq,vi,cqi;
  if(kind=="ER"){vq=c.FanoER(2.9,nq,97.,w)*nq;vi=af*af*vq+nq*af*(1-af);cqi=af*vq;}
  else{vi=std::max(0.,w[0]+w[11]*ni)*ni;vq=vi+std::max(0.,w[1]+w[12]*(nq-ni))*(nq-ni);cqi=vi;}
  double om=kind=="ER"?c.RecombOmegaER(97.,y.ElectronYield/nq,nq,w):c.RecombOmegaNR(y.ElectronYield/nq,w);
  double lam=kind=="NR"&&w[2]<0?std::max(1e-6,1+w[2]):1.;
  double vr=lam*(1-p)*p*ni+om*om*ni*ni;
  if(mode=="parameters"){
   std::cout<<kind<<','<<e<<','<<y.PhotonYield<<','<<y.ElectronYield<<','<<ni<<','<<vq<<','<<vi<<','<<cqi<<','<<vr<<','<<alpha(y,c,d,w)<<'\n';continue;
  }
  if(mode=="band"){
   // Fixed central radius/height, perfect position knowledge. Public NEST
   // detector simulation, not the collaboration's position-weighted selections.
   for(int j=0;j<draws;++j){
    double energy=1+(e-1)*RandomGen::rndm()->rand_uniform();
    auto yy=kind=="NR"?c.GetYieldNR(energy,2.9,97.,131.,nr):c.GetYieldBetaGR(energy,2.9,97.,er,1.);
    auto q=c.GetQuanta(yy,2.9,w,-999.);std::vector<int64_t>t;std::vector<double>a;
    double z=750,dt=(d.get_TopDrift()-z)/vd;
    auto s1=c.GetS1(q,0,0,z,0,0,z,vd,vd,kind=="NR"?NEST::NR:NEST::beta,j,97.,energy,NEST::S1CalculationMode::Parametric,-1,t,a);
    auto s2=c.GetS2(q.electrons,0,0,z,0,0,z,dt,vd,j,97.,NEST::S2CalculationMode::Full,-1,t,a,g2);
    std::cout<<kind<<','<<energy<<','<<s1[5]<<','<<s2[7]<<','<<s2[4]<<'\n';
   }continue;
  }
  int nx,ny;if(!(std::cin>>nx>>ny)||nx<2||ny<2)throw std::runtime_error("bins");
  std::vector<double>x(nx),s2(ny);for(auto&a:x)std::cin>>a;for(auto&a:s2)std::cin>>a;
  std::vector<long>counts((nx+1)*(ny+1));
  for(int j=0;j<draws;++j){
   auto q=c.GetQuanta(y,2.9,w,-999.);
   int ph=RandomGen::rndm()->binom_draw(q.photons,.110),pe=ph+RandomGen::rndm()->binom_draw(ph,.214);
   double a=RandomGen::rndm()->rand_gauss(pe,.338*sqrt(pe),false)/1.214;
   int ne=RandomGen::rndm()->binom_draw(q.electrons,.70);
   double b=RandomGen::rndm()->rand_gauss(ne,.35*sqrt(ne),false)*34.5/.70;
   int ix=std::upper_bound(x.begin(),x.end(),a)-x.begin(),iy=std::upper_bound(s2.begin(),s2.end(),b)-s2.begin();
   counts[ix*(ny+1)+iy]++;
  }
  for(int i=0;i<=nx;++i)for(int j=0;j<=ny;++j)std::cout<<kind<<','<<e<<','<<i<<','<<j<<','<<counts[i*(ny+1)+j]<<','<<draws<<'\n';
 }
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 2;}}

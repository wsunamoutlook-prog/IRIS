// Export the pinned NEST recombination distribution, not just its covariance.
// The source library and historical mean/quanta drivers are unchanged.
#define main previous_mean_driver_main
#include "nest_lz_means.cpp"
#undef main
#include "RandomGen.hh"
#include <fstream>

double recombination_skew(const NEST::YieldResult& y, double density,
                          PaperNEST& calc) {
  double nq=y.PhotonYield+y.ElectronYield;
  if(nq>1e4 || y.ElectricField>4e3 || y.ElectricField<50.) return 0.;
  if(y.Lindhard<1.) return 2.220; // declared WS2024 proxy
  // Pinned NEST.cpp GetQuanta, with its default SkewnessER=-999 convention.
  // Nq / (Nq/E) recovers the yield model's energy via WorkFunction.
  LZ_Detector_2024 d;d.set_OldW13eV(true);
  auto w=calc.WorkFunction(density,d.get_molarMass(),true);
  double e=1e-3*w.Wq_eV*nq,f=y.ElectricField;
  return (1.39+4.*std::exp(-f/225.)*(1.-std::exp(-e/7.7)))/(1.+std::exp((e-26.7)/6.4))
        +22.1*std::exp(-e/54.)*std::exp(-std::sqrt(f/71.))/(1.+std::exp(-(e-26.7)/6.4));
}

int main(int argc,char** argv) {
 try {
  if(argc!=2 && argc!=4)throw std::runtime_error("output mode [seed draws]");
  std::string mode=argv[1];bool mc=mode=="mc";
  if(!mc && mode!="parameters")throw std::runtime_error("mode");
  if((mc && argc!=4)||(!mc && argc!=2))throw std::runtime_error("mode arguments");
  int draws=mc?std::stoi(argv[3]):0;
  if(mc && (draws<10000 || draws>1000000))throw std::runtime_error("draw budget");
  if(mc)RandomGen::rndm()->SetSeed(std::stoul(argv[2]));
  std::vector<double> er(10), widths(8), nr(12),high(3);
  for(auto* v:{&er,&widths,&nr,&high})for(double& x:*v)
   if(!(std::cin>>x)||!std::isfinite(x))throw std::runtime_error("parameters");
  LZ_Detector_2024 detector;detector.set_OldW13eV(true);PaperNEST calc(&detector,widths);
  std::vector<double> f={.404,.393,.0383,.497,.1906,2.220,.3,.04311,.15505,.46894,-.26564,0.,0.};
  std::cout<<std::setprecision(17);
  if(!mc)std::cout<<"kind,energy_keV,photons,electrons,ions,q_var,i_var,cov_qi,rec_var,skew\n";
  else std::cout<<"kind,energy_keV,xbin,ybin,count,draws\n";
  std::string kind;double e;
  while(std::cin>>kind>>e){
   if(e<1 || e>(kind=="NR"?700:200))throw std::runtime_error("domain");
   NEST::YieldResult y;
   if(kind=="NR") {auto p=nr;if(e>high[2])p[9]+=high[0]*std::log1p(high[1]*(e-high[2]));
    y=calc.GetYieldNR(e,2.9,97.,131.,p);}
   else if(kind=="ER")y=calc.GetYieldBetaGR(e,2.9,97.,er,1.);
   else throw std::runtime_error("kind");
   double nq=y.PhotonYield+y.ElectronYield,alf=1/(1+y.ExcitonRatio),ni=nq*alf;
   double p=y.ElectronYield/ni,r=1-p;
   if(p<=0 || p>=1 || y.ExcitonRatio<0)throw std::runtime_error("unsupported partition");
   double vq,vi,cqi;
   if(kind=="ER") {vq=calc.FanoER(2.9,nq,97.,f)*nq;vi=alf*alf*vq+nq*alf*(1-alf);cqi=alf*vq;}
   else {vi=f[0]*ni;vq=vi+f[1]*(nq-ni);cqi=vi;}
   double omega=kind=="ER"?calc.RecombOmegaER(97.,y.ElectronYield/nq,nq,f):calc.RecombOmegaNR(y.ElectronYield/nq,f);
   double vr=r*p*ni+omega*omega*ni*ni,skew=recombination_skew(y,2.9,calc);
   if(!mc)std::cout<<kind<<','<<e<<','<<y.PhotonYield<<','<<y.ElectronYield<<','<<ni<<','<<vq<<','<<vi<<','<<cqi<<','<<vr<<','<<skew<<'\n';
   else {
    // Independent event reference: exact GetQuanta; binomial photon detection,
    // double-photoelectron production, extraction, Gaussian SPE/SE resolution.
    // Bin edges supplied by the Python protocol, including +/- infinity tails.
    int nx,ny;if(!(std::cin>>nx>>ny)||nx<2||ny<2)throw std::runtime_error("bins");
    std::vector<double>x(nx),ys(ny);for(double& a:x)std::cin>>a;for(double& a:ys)std::cin>>a;
    std::vector<long>counts((nx+1)*(ny+1));
    for(int j=0;j<draws;j++){
     auto q=calc.GetQuanta(y,2.9,f,-999.);
     int photons=RandomGen::rndm()->binom_draw(q.photons,.110);
     int pe=photons+RandomGen::rndm()->binom_draw(photons,.214);
     double s1=RandomGen::rndm()->rand_gauss(pe,.338*std::sqrt(pe),false)/1.214;
     int ne=RandomGen::rndm()->binom_draw(q.electrons,.70);
     double s2=RandomGen::rndm()->rand_gauss(ne,.35*std::sqrt(ne),false)*34.5/.70;
     int xi=std::upper_bound(x.begin(),x.end(),s1)-x.begin();
     int yi=std::upper_bound(ys.begin(),ys.end(),s2)-ys.begin();
     counts[xi*(ny+1)+yi]++;
    }
    for(int j=0;j<=nx;j++)for(int k=0;k<=ny;k++)
     std::cout<<kind<<','<<e<<','<<j<<','<<k<<','<<counts[j*(ny+1)+k]<<','<<draws<<'\n';
   }
  }
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}
}

// Independent linked upstream NEST quanta, no overridden yield/width functions.
// Detector folding/selection remains an explicitly separate recast approximation.
#include "NEST.hh"
#include "LZ_WS2024.hh"
#include "RandomGen.hh"
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <cmath>
int main(int argc,char** argv) {
 try {
  if(argc!=3)throw std::runtime_error("seed draws required");
  int draws=std::stoi(argv[2]);if(draws<20000||draws>500000)throw std::runtime_error("draw budget");
  RandomGen::rndm()->SetSeed(std::stoul(argv[1]));
  LZ_Detector_2024 d;d.SetEFT2024Configuration();d.set_OldW13eV(true);
  NEST::NESTcalc c(&d);
  const auto nr=d.get_henr_nr_yield_params(),er=d.get_henr_er_yield_params(),w=d.get_henr_nr_er_width_params();
  std::cout<<std::setprecision(17)<<"kind,energy_keV,photons,electrons,var_photons,var_electrons,cov_photons_electrons,draws,mean_photons,mean_electrons,omega\n";
  std::string kind;double e;
  while(std::cin>>kind>>e) {
   if(e<1||e>(kind=="NR"?700:200))throw std::runtime_error("outside declared grid");
   NEST::YieldResult y;
   if(kind=="NR")y=c.GetYieldNR(e,2.9,97.,131.,nr);
   else if(kind=="ER")y=c.GetYieldBetaGR(e,2.9,97.,er,1.);
   else throw std::runtime_error("kind");
   double mp=0,me=0,vp=0,ve=0,cov=0;
   for(int i=1;i<=draws;++i){
    auto q=c.GetQuanta(y,2.9,w,-999.);
    double dp=q.photons-mp,de=q.electrons-me;
    mp+=dp/i;me+=de/i;vp+=dp*(q.photons-mp);ve+=de*(q.electrons-me);cov+=dp*(q.electrons-me);
   }
   double nq=y.PhotonYield+y.ElectronYield;
   double omega=kind=="ER"?c.RecombOmegaER(97.,y.ElectronYield/nq,nq,w):c.RecombOmegaNR(y.ElectronYield/nq,w);
   if(!(mp>0&&me>0&&vp>0&&ve>0))throw std::runtime_error("invalid moments");
   std::cout<<kind<<','<<e<<','<<mp<<','<<me<<','<<vp/(draws-1)<<','<<ve/(draws-1)<<','<<cov/(draws-1)<<','<<draws<<','<<y.PhotonYield<<','<<y.ElectronYield<<','<<omega<<'\n';
  }
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}
}

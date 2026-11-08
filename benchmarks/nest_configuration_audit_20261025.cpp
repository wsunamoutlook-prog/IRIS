// Bounded configuration comparisons; does not modify upstream NEST.
#include "NEST.hh"
#include "LZ_WS2024.hh"
#include "RandomGen.hh"
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <cmath>
int main(int argc,char**argv){try{
 if(argc!=4)throw std::runtime_error("case seed draws_per_kind");
 std::string mode=argv[1];int n=std::stoi(argv[3]);
 if(mode!="exec_beta"&&mode!="volume"&&mode!="full_s1")throw std::runtime_error("case");
 if(n<10000||n>300000)throw std::runtime_error("draw budget");
 RandomGen::rndm()->SetSeed(std::stoul(argv[2]));LZ_Detector_2024 d;
 d.SetEFT2024Configuration();d.set_OldW13eV(true);NEST::NESTcalc c(&d);
 auto nr=d.get_henr_nr_yield_params(),er=d.get_henr_er_yield_params(),w=d.get_henr_nr_er_width_params();
 auto g2=c.CalculateG2(0);double field=97.,rho=2.9,vd=c.SetDriftVelocity(d.get_T_Kelvin(),rho,field,d.get_p_bar());
 std::cout<<std::setprecision(17)<<"kind,energy_keV,S1c,S2c,rawS2,x_mm,y_mm,z_mm\n";
 std::cerr<<"mode="<<mode<<" g1="<<d.get_g1()<<" g2="<<g2[3]<<" field="<<field<<" density="<<rho<<"\n";
 for(bool isNR:{false,true})for(int i=0;i<n;i++){
  double e=1+(isNR?329:199)*RandomGen::rndm()->rand_uniform(),x=0,y=0,z=750;
  // A declared cylinder sensitivity test, NOT an inferred LZ FV/calibration distribution.
  if(mode=="volume"){
   double r=600*sqrt(RandomGen::rndm()->rand_uniform()),phi=2*M_PI*RandomGen::rndm()->rand_uniform();
   x=r*cos(phi);y=r*sin(phi);z=200+1100*RandomGen::rndm()->rand_uniform();
  }
  auto yields=isNR?c.GetYieldNR(e,rho,field,131.,nr):c.GetYieldBetaGR(e,rho,field,er,1.);
  // execNEST.cpp supplies 0., unlike the -999. LUX-library default used previously.
  auto q=c.GetQuanta(yields,rho,w,mode=="volume"?-999.:0.);
  std::vector<int64_t>t;std::vector<double>a;
  auto s1=c.GetS1(q,x,y,z,x,y,z,vd,vd,isNR?NEST::NR:NEST::beta,i,field,e,
   mode=="full_s1"?NEST::S1CalculationMode::Full:NEST::S1CalculationMode::Parametric,-1,t,a);
  auto s2=c.GetS2(q.electrons,x,y,z,x,y,z,(d.get_TopDrift()-z)/vd,vd,i,field,NEST::S2CalculationMode::Full,-1,t,a,g2);
  std::cout<<(isNR?"NR":"ER")<<','<<e<<','<<s1[5]<<','<<s2[7]<<','<<s2[4]<<','<<x<<','<<y<<','<<z<<'\n';
 }
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 2;}}

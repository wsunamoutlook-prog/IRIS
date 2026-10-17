// Stochastic quanta moments, paper-tuned means and ER omega; NOT a full detector.
#define main mean_driver_main
#include "nest_lz_means.cpp"
#undef main
#include "RandomGen.hh"

int main(int argc, char** argv) {
  try {
    if (argc != 3) throw std::runtime_error("seed and draws required");
    unsigned long seed = std::stoul(argv[1]); int draws = std::stoi(argv[2]);
    if (draws < 2000 || draws > 100000) throw std::runtime_error("draw budget");
    RandomGen::rndm()->SetSeed(seed);
    std::vector<double> er(10), widths(8), nr(12), high(3);
    for (auto* v : {&er,&widths,&nr,&high}) for (double& x:*v)
      if (!(std::cin >> x) || !std::isfinite(x)) throw std::runtime_error("parameters");
    LZ_Detector_2024 detector; detector.set_OldW13eV(true);
    PaperNEST calc(&detector,widths);
    // Public WS2024 width parameters are an explicitly UNVALIDATED proxy for
    // missing 2026 NR widths. ER omega is overridden by the 2026 paper above.
    std::vector<double> fluct={.404,.393,.0383,.497,.1906,2.220,.3,.04311,.15505,.46894,-.26564,0.,0.};
    std::cout << std::setprecision(17)
      << "kind,energy_keV,photons,electrons,var_photons,var_electrons,cov_photons_electrons,draws\n";
    std::string kind; double energy;
    while (std::cin >> kind >> energy) {
      if (!(energy>=1 && energy<=700)) throw std::runtime_error("energy domain");
      NEST::YieldResult yields;
      if(kind=="NR") {
        auto p=nr;
        if(energy>high[2]) p[9]+=high[0]*std::log1p(high[1]*(energy-high[2]));
        yields=calc.GetYieldNR(energy,2.9,97.,131.,p);
      } else if(kind=="ER" && energy<=200) yields=calc.GetYieldBetaGR(energy,2.9,97.,er,1.);
      else throw std::runtime_error("kind/domain");
      double mp=0,me=0,vp=0,ve=0,cov=0;
      for(int i=1;i<=draws;i++) {
        auto q=calc.GetQuanta(yields,2.9,fluct,-999.);
        double dp=q.photons-mp,de=q.electrons-me;
        mp+=dp/i; me+=de/i;
        vp+=dp*(q.photons-mp);ve+=de*(q.electrons-me);cov+=dp*(q.electrons-me);
      }
      if(!(mp>0 && me>0 && vp>0 && ve>0)) throw std::runtime_error("moments");
      std::cout<<kind<<','<<energy<<','<<mp<<','<<me<<','<<vp/(draws-1)<<','
        <<ve/(draws-1)<<','<<cov/(draws-1)<<','<<draws<<'\n';
    }
    if(!std::cin.eof()) throw std::runtime_error("request");
  } catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 2;}
}

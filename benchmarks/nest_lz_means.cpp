// Paper-defined adapter on unmodified NEST v2.4.5beta. Mean quanta only.
// No event simulation, acceptance, PDF, or LZ calibration claim.
#include "NEST.hh"
#include "LZ_WS2024.hh"
#include <iomanip>
#include <stdexcept>

class PaperNEST : public NEST::NESTcalc {
 public:
  std::vector<double> er_widths;
  PaperNEST(VDetector* d, const std::vector<double>& p)
      : NEST::NESTcalc(d), er_widths(p) {}
  double RecombOmegaER(double, double, double nq,
                      const std::vector<double>&) override {
    if (!(nq > 0)) throw std::runtime_error("Nonpositive Nq");
    const double x = std::log10(nq);
    double sum = 0;
    for (int i : {0, 4}) {
      const double z = (x - er_widths[i+1]) / er_widths[i+2];
      sum += er_widths[i] * (1 + std::erf(er_widths[i+3]*z/std::sqrt(2.)))
             * std::exp(-z*z/2.);
    }
    return sum; // Supplement Eq. (4); no clipping or normalization added.
  }
};

int main() {
  try {
    std::vector<double> er(10), widths(8), nr(12), high(3);
    for (auto* vec : {&er, &widths, &nr, &high})
      for (double& x : *vec)
        if (!(std::cin >> x) || !std::isfinite(x)) throw std::runtime_error("Bad parameters");
    LZ_Detector_2024 detector;
    detector.set_OldW13eV(true);
    PaperNEST calc(&detector, widths);
    std::cout << std::setprecision(17);
    std::cout << "kind,energy_keV,A,density_g_cm3,field_V_cm,p_exponent,photons,electrons,ER_sigma_p,molar_mass_g_mol,old_W\n";
    std::string kind; double energy, a, rho, field;
    while (std::cin >> kind >> energy >> a >> rho >> field) {
      if (!(energy >= .5 && energy <= 300 && a >= 124 && a <= 136 && std::floor(a)==a
            && rho >= 2.8 && rho <= 3.1 && field >= 50 && field <= 200))
        throw std::runtime_error("Out of benchmark domain");
      NEST::YieldResult y;
      double exponent = nr[9];
      if (kind == "NR_tuned" || kind == "NR_constant_p" || kind == "NR_default") {
        auto p = kind == "NR_default" ? default_NRYieldsParam : nr;
        if (kind == "NR_tuned" && energy > high[2])
          p[9] += high[0] * std::log1p(high[1]*(energy-high[2]));
        exponent = p[9];
        y = calc.GetYieldNR(energy, rho, field, a, p);
      } else if (kind == "ER_tuned") {
        if (energy < 1.) throw std::runtime_error("ER fit below 1 keV is outside validated benchmark domain");
        y = calc.GetYieldBetaGR(energy, rho, field, er, 1.);
      } else throw std::runtime_error("Unknown request kind");
      const double sigma = calc.RecombOmegaER(field, 0., y.PhotonYield+y.ElectronYield, {});
      std::cout << kind << ',' << energy << ',' << a << ',' << rho << ',' << field << ','
                << exponent << ',' << y.PhotonYield << ',' << y.ElectronYield << ',' << sigma
                << ',' << detector.get_molarMass() << ',' << detector.get_OldW13eV() << '\n';
    }
    if (!std::cin.eof()) throw std::runtime_error("Malformed request");
  } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 2; }
}

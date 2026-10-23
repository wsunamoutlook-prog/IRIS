"""Incoming-DM search coordinates; not a relic or unitarity mass theorem."""

MASS_MIN_GEV = 1.0
MASS_MAX_GEV = 100_000.0
MASS_SEARCH_VERSION = 'incoming-mass-log10-1'


def mass_search_policy():
    return dict(version=MASS_SEARCH_VERSION, parameter='mass_GeV',
                lower_GeV=MASS_MIN_GEV, upper_GeV=MASS_MAX_GEV,
                scale='log10', coordinate='log10(mass_GeV / 1 GeV)',
                coordinate_bounds=[0., 5.], fixed_mass_controls_allowed=True,
                meaning='Finite search domain, not thermal relic or all-channel unitarity certification',
                applicability='Registered lifetime, matching, response and numerical domains still apply independently')

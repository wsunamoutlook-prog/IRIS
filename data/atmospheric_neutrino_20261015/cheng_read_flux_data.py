#!/usr/bin/env python3
"""
Read atmospheric neutrino flux data files.

Supports all three format variants:
  - 01-01: average over all directions (1 block)
  - 20-01: 20 zenith bins, averaged over all azimuthal angles (20 blocks)
  - 20-12: 20 zenith × 12 azimuthal bins (240 blocks)

Usage:
    from read_flux_data import load_flux_file

    blocks, energy = load_flux_file('juno-ally-20-01-solmin.d')
    for b in blocks:
        print(f"cosZ=[{b['cosZ_low']:.2f}, {b['cosZ_high']:.2f}], "
              f"phi=[{b['phi_low']}, {b['phi_high']}]")
        # b['data'] has columns: [E(GeV), NuMu, NuMubar, NuE, NuEbar]
"""

import re
import os
import numpy as np


def load_flux_file(filepath):
    """
    Load a flux data file.

    Args:
        filepath: Path to the .d file.

    Returns:
        blocks: List of dicts, each containing:
            - 'cosZ_low', 'cosZ_high': float, zenith angle range (cosine)
            - 'phi_low', 'phi_high': float, azimuthal angle range (degrees)
            - 'data': numpy array with columns [E(GeV), NuMu, NuMubar, NuE, NuEbar]
        energy: 1D numpy array of energy values (GeV), same for all blocks.
    """
    blocks = []
    current_block = None
    current_lines = []

    header_pattern = re.compile(
        r'average flux in \[cosZ =\s*(-?[\d.]+)\s*--\s*(-?[\d.]+),'
        r'\s*phi_Az =\s*(-?[\d.]+)\s*--\s*(-?[\d.]+)\]'
    )

    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            # Check for block header
            match = header_pattern.match(line)
            if match:
                # Save previous block
                if current_block is not None and current_lines:
                    current_block['data'] = np.array(current_lines, dtype=float)
                    blocks.append(current_block)

                # Start new block
                current_block = {
                    'cosZ_low': float(match.group(1)),
                    'cosZ_high': float(match.group(2)),
                    'phi_low': float(match.group(3)),
                    'phi_high': float(match.group(4)),
                }
                current_lines = []
                continue

            # Skip column header line
            if line.startswith('Enu(GeV)'):
                continue

            # Data line
            parts = line.split()
            if len(parts) >= 5:
                current_lines.append(parts)

    # Save last block
    if current_block is not None and current_lines:
        current_block['data'] = np.array(current_lines, dtype=float)
        blocks.append(current_block)

    if not blocks:
        raise ValueError(f"No valid data blocks found in {filepath}")

    # Extract energy from first block
    energy = blocks[0]['data'][:, 0]

    return blocks, energy


def load_flux_table(filepath):
    """
    Load a flux data file and return a structured dictionary.

    Args:
        filepath: Path to the .d file.

    Returns:
        dict with keys:
            'energy': 1D array of energy values (GeV)
            'numu', 'numubar', 'nue', 'nuebar': arrays of shape
                (n_blocks, n_energy) — flux in (m² sec sr GeV)⁻¹
            'cosZ_low', 'cosZ_high', 'phi_low', 'phi_high': arrays of
                shape (n_blocks,) — angle ranges for each block
            'n_zenith', 'n_phi': number of zenith/phi bins
    """
    blocks, energy = load_flux_file(filepath)

    n_blocks = len(blocks)
    n_energy = len(energy)

    numu = np.zeros((n_blocks, n_energy))
    numubar = np.zeros((n_blocks, n_energy))
    nue = np.zeros((n_blocks, n_energy))
    nuebar = np.zeros((n_blocks, n_energy))
    cosZ_low = np.zeros(n_blocks)
    cosZ_high = np.zeros(n_blocks)
    phi_low = np.zeros(n_blocks)
    phi_high = np.zeros(n_blocks)

    for i, b in enumerate(blocks):
        numu[i, :] = b['data'][:, 1]
        numubar[i, :] = b['data'][:, 2]
        nue[i, :] = b['data'][:, 3]
        nuebar[i, :] = b['data'][:, 4]
        cosZ_low[i] = b['cosZ_low']
        cosZ_high[i] = b['cosZ_high']
        phi_low[i] = b['phi_low']
        phi_high[i] = b['phi_high']

    # Determine format from number of unique cosZ and phi bins
    unique_cosZ = len(set(zip(cosZ_low, cosZ_high)))
    unique_phi = len(set(zip(phi_low, phi_high)))

    return {
        'energy': energy,
        'numu': numu,
        'numubar': numubar,
        'nue': nue,
        'nuebar': nuebar,
        'cosZ_low': cosZ_low,
        'cosZ_high': cosZ_high,
        'phi_low': phi_low,
        'phi_high': phi_high,
        'n_zenith': unique_cosZ,
        'n_phi': unique_phi,
        'format': f"{unique_cosZ:02d}-{unique_phi:02d}",
    }


def print_summary(filepath):
    """Print a summary of a flux data file."""
    result = load_flux_table(filepath)
    print(f"File: {filepath}")
    print(f"  Format: {result['format']} "
          f"({result['n_zenith']} zenith × {result['n_phi']} phi bins)")
    print(f"  Energy range: {result['energy'][0]:.4f} "
          f"- {result['energy'][-1]:.2f} GeV "
          f"({len(result['energy'])} points)")
    print(f"  Flux range (NuMu): "
          f"{result['numu'].min():.2e} - {result['numu'].max():.2e} "
          f"(m² sec sr GeV)⁻¹")


# ============================================================
# Command-line usage
# ============================================================
if __name__ == '__main__':
    import sys

    if len(sys.argv) > 1:
        filepath = sys.argv[1]
    else:
        # Default: show a sample file
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        filepath = os.path.join(
            base, 'JUNO', 'solar-min_without-muon-in-earth',
            'juno-ally-20-01-solmin.d'
        )

    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        sys.exit(1)

    print_summary(filepath)
    print()

    # Show first 2 blocks as example
    blocks, energy = load_flux_file(filepath)
    for i, b in enumerate(blocks[:2]):
        print(f"Block {i+1}: cosZ=[{b['cosZ_low']:.2f}, {b['cosZ_high']:.2f}], "
              f"phi=[{b['phi_low']:.0f}, {b['phi_high']:.0f}]")
        print(f"  E[0]={energy[0]:.4f} GeV: "
              f"NuMu={b['data'][0,1]:.4e}, "
              f"NuMubar={b['data'][0,2]:.4e}, "
              f"NuE={b['data'][0,3]:.4e}, "
              f"NuEbar={b['data'][0,4]:.4e}")
        print(f"  E[-1]={energy[-1]:.2f} GeV: "
              f"NuMu={b['data'][-1,1]:.4e}, "
              f"NuMubar={b['data'][-1,2]:.4e}, "
              f"NuE={b['data'][-1,3]:.4e}, "
              f"NuEbar={b['data'][-1,4]:.4e}")

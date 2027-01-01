# Four-bit synchronous integrate-and-fire neuron with side-contacted field-effect diodes

This repository provides a five-terminal S-FED model, a synchronous digital neuron and a 22 nm low-power PTM CMOS reference. The model describes a fixed 300 K structure with a 25 nm gated span and 1 µm width. The Verilog-A core uses the v2 current fit and the v3 charge fit. The earlier lookup table and original neuron tops are retained for historical comparison.

## What the simulations show

The inputs are clock-aligned. Each pulse covers one rising edge. A threshold of 3 produces a repeating count of 1, 2, 0, with a registered output pulse on the third input. The first three rising clock edges clear the state under active-high reset.

At 1 GHz, both Cadence simulations matched the expected count and firing flag on all 37 clock edges. Clock and input edges were 5 ps. The active interval from 3.75 to 33.75 ns contained 15 inputs and five output pulses.

| Quantity | S-FED | PTM CMOS |
|---|---:|---:|
| Supply voltage | 1.2 V | 0.95 V |
| Mean supply power | 129.15 µW | 307.57 µW |
| Energy per firing | 0.775 pJ | 1.845 pJ |
| Mean clock-to-output delay | 24.01 ps | 87.15 ps |
| Mean input-to-output delay | 724.01 ps | 787.15 ps |

The power calculation integrates signed voltage-source currents from VDD and the threshold supply, plus the 0.6 V S-FED bulk supply. It excludes the external clock, input and reset drivers. It includes all activity between firings. The results describe nominal schematic simulations with unloaded outputs. The CMOS reference uses W = 1 µm and L = 22 nm for both polarities. The comparison depends on these design choices.

At threshold 3 and 9 GHz with 5 ps edges and 110 ps of input lead time, S-FED passed all 37 edges. CMOS missed all five expected output pulses. The S-FED trial at 10 GHz and the CMOS trial at 2 GHz failed the state checks.

### S-FED at threshold 8

The **4 GHz** run matched all 68 rising edges in Cadence Spectre. The counter held 6 through the idle edge after inputs 6, 14, 22 and 30. It then reached 7, fired once and cleared on the next input. The mean clock-to-output delay was 23.93 ps over four firings. At one sampled input every two cycles, the input rate was 2 GHz and the output rate was 250 MHz.

| Clock | Input lead / hold | Correct edges | Output rises by input number | First error |
|---|---:|---:|---|---|
| 4 GHz | 200 / 45 ps | 68/68 | 8, 16, 24, 32 | None |
| 4.5 GHz | 220 / 40 ps | 27/68 | None | Cleared 6 on idle edge 16 |
| 5 GHz | 198 / 36 ps | 36/68 | None | Cleared 4 on idle edge 12 |

These are three tested conditions with 5 ps clock and input transitions. Lead and hold are measured at 0.6 V. The input timing varies with frequency. The 4 GHz result establishes a working point for this threshold and stimulus. A frequency limit across thresholds would require additional tests.

## Run the validation

Use Python 3.10 or later with NumPy 2 and pandas. From the repository root run

```sh
python -m pip install "numpy>=2" "pandas>=2"
python validation/reproduce.py
```

The script reads the fitted coefficient card, evaluates the analytic current and charge equations, checks the derivatives, and compares 1,248 withheld biases to ATLAS. It checks the stack sweeps, four DC modes, gate charge integrals and inverter delays. It scores the neuron traces at both thresholds and recomputes the 1 GHz signed supply integrals. The checks run independently of simulator licenses.

The [data guide](validation/README.md) defines the columns and sample selection.

To reproduce the figures, start MATLAB in the repository root and run the commands below. The script checks the logic hierarchy and writes PDF and PNG figures, including the threshold-8 count sequences in `FigS19`. The figure code was tested in MATLAB R2015b.

```matlab
addpath('MATLAB')
make_figures(pwd,fullfile(pwd,'Figures'))
```

## Set up the S-FED cell in Virtuoso

1. Place [SFED.va](S-FED/SFED_Model/v3/SFED.va) beside [SFED_25nm.scs](S-FED/SFED_Model/v3/SFED_25nm.scs). The card includes the core and declares the model `SFED_ADE`.
2. Use [SFED_wrapper.va](S-FED/SFED_Model/v3/SFED_wrapper.va) as the `veriloga` view of the existing `SFED` cell. Preserve the five pins in order `d, gs, gd, s, b`. ATLAS calls the source-side gate `well` and the drain-side gate `gate`.
3. Add the card in ADE Model Libraries with the section blank. Use only one definition of the core. The wrapper instantiates the card model.
4. Use the existing gate views with [IF_NEURON4bit_SYNC_RST.va](S-FED/Neuron/IF_NEURON4bit_SYNC_RST.va) as the top cell. Set `bulk` to 0.6 V and VDD to 1.2 V. For threshold 3, connect `t0` and `t1` to a separate 1.2 V threshold source and ground `t2` and `t3`. For threshold 8, connect only `t3` to that source and ground `t0`, `t1` and `t2`.
5. The positive-edge register samples `spike_in` directly. Provide a synchronized input. Keep the threshold fixed from reset through the test. The four-bit adder omits its carry-out. The valid range is 1–15 with the count below the threshold.

The CMOS alternative is [IF_NEURON4bit_SYNC_RST_MOS.va](MOS/Neuron/IF_NEURON4bit_SYNC_RST_MOS.va). Use the PTM library section `22nm`, separate 0.95 V supply and threshold sources and the corresponding MOS gates. The standalone Spectre versions include the MOS device definitions.

### ADE-L settings for the 4 GHz run

Use two `analogLib/vpulse` sources with the following field values. Both swing from 0 to 1.2 V. Identify the sources by their connections to `clk` and `spike_in`.

| Field | Clock | Input |
|---|---:|---:|
| Period | 250p | 500p |
| Delay time | 125p | 925p |
| Rise time | 5p | 5p |
| Fall time | 5p | 5p |
| Pulse width | 120p | 240p |

For reset use `analogLib/vpwl` with three time–voltage pairs `(0, 1.2)`, `(750p, 1.2)` and `(775p, 0)`. Set the transient stop time to `17.01n`, maxstep to `0.5p`, accuracy to conservative and leave Skip DC unchecked. The first input is sampled at 1.1275 ns. The first firing follows the 4.6275 ns clock edge.

## Standalone Spectre examples

Run from the relevant [S-FED](S-FED/Spectre/) or [MOS](MOS/Spectre/) directory so the relative includes resolve. The 1 and 9 GHz examples reconstruct the timing from the archived waveforms. The standalone netlists were checked for connectivity and require a licensed Spectre run for simulator verification. The supplied data came from the ADE simulations.

```sh
spectre S-FED_1GHz_tb.scs
```

The 1 and 9 GHz decks save source currents at the positive pins. Reverse that sign to obtain current delivered by the source. The archived ADE files use negative-pin currents directly.

The threshold-8 decks for [4 GHz](S-FED/Spectre/S-FED_4GHz_theta8_tb.scs), [4.5 GHz](S-FED/Spectre/S-FED_4p5GHz_theta8_tb.scs) and [5 GHz](S-FED/Spectre/S-FED_5GHz_theta8_tb.scs) save negative-pin currents and internal state nodes. They reconstruct the three ADE stimuli for separate Spectre runs.

## ATLAS characterization

Use a fresh directory per job. The [quick](characterization/quick/) and [optimized](characterization/optimized/) decks use the same fixed device. Run `S-FED.in` in DeckBuild, then run `python extract_sfed.py` and `python check.py` in the working directory. The optimized run is the basis for the model. The [stack](characterization/stack/) deck probes switching excursions. The [inverter](characterization/inverter/) deck requires the original `sfed.str` in the working directory. The [extended](characterization/extended/) deck is an optional exploration outside the fixed-device calibration.

The historical `SFED_VERILOG_v22.va`, the original `IF_NEURON_VERILOG4.va` and `IF_NEURON_MOS_VERILOG4.va` tops and earlier conversion scripts are retained for reference. Use the synchronous tops and v3 model for the calculations above.

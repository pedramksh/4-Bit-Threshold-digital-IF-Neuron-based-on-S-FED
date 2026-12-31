# Validation data

The files contain numerical simulation data and derived comparisons. They omit simulator log headers and machine-specific information. Voltage is in V, time in seconds, current in A, capacitance in F unless the column ends in `_fF`, and conductance in S.

- `atlas_operating_points.csv.gz` contains 8,694 operating points. The `requested` column distinguishes programmed biases from extra solver points. `fit_role` records the original split. The first capacitance suffix identifies the response terminal, the second the driven terminal. The 1 MHz validation rows are disjoint from the training set.
- `qscv.csv` and `transient.csv` contain the gate ramps and displacement-charge integrals for independent checks of the AC sign convention.
- `stack.csv` contains the six stack sweeps. The 25 held-out excursion points were excluded from the v3 fit. The v2 comparison columns contain the prior model predictions. The other 36 in-range cases provide a separate check.
- `dc.csv` records four DC modes. Only rows marked `direct` enter the error metrics. The Cadence currents use v2, which has the same conduction law as v3.
- `inverter_trace.csv` gives the matched 40 ps ATLAS and Cadence cycle. `inverter.csv` adds the repeated Cadence measurements.
- `sfed_1.csv.gz` and `cmos_1.csv.gz` preserve every saved voltage and supply-current sample on the common time grid. Power is integrated with the original time spacing. Source current is positive into the negative terminal.
- The other neuron files retain the two samples bracketing each half-supply crossing and the trace endpoints. They support state and timing checks. The 5–9 GHz S-FED series with 25 ps edges includes `sfed_9_slow`. The remaining traces use 5 ps clock and input edges. The 5 and 8 GHz files lack a reset trace. For these two runs the output state is scored from the observed initial zero count.

The labels `sfed` and `cmos` identify the technology. The suffix gives the clock frequency in GHz. Threshold is 3 for all runs. The numerical checker reads the fitted model card directly and evaluates its equations with unit multiplicity.

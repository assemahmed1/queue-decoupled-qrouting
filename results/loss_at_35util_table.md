# Packet Loss at 35% Target Link Utilisation (N=20)

All 18 configurations exhibiting non-zero mean packet loss ($> 0.000\%$). All omitted topology-policy combinations exhibit exactly $0.000\%$ packet loss.

| Topology | Policy | Mean Loss (%) | 95% CI (%) | Replicates with Loss |
|---|---|---:|---:|:---:|
| Abilene | V0 frozen | 1.946 | ±3.464 | 2/20 |
| BA-15 | V0 online (original) | 0.036 | ±0.035 | 6/20 |
| BA-15 | V1 online (low α) | 0.114 | ±0.085 | 7/20 |
| BA-15 | V0 frozen | 1.334 | ±1.264 | 9/20 |
| BA-15 | V1 frozen | 6.930 | ±9.411 | 8/20 |
| BA-30 | Damped Dijkstra (1 s, α=0.1) | 0.000104 | ±0.000219 | 1/20 |
| BA-30 | V4 online (softmax+α) | 0.000764 | ±0.001600 | 1/20 |
| BA-30 | V3 frozen | 0.006 | ±0.013 | 1/20 |
| BA-30 | V2 online (decay α) | 0.054 | ±0.112 | 1/20 |
| BA-30 | V0 online (original) | 0.136 | ±0.137 | 4/20 |
| BA-30 | V1 online (low α) | 0.149 | ±0.158 | 5/20 |
| BA-30 | Dijkstra (static) | 0.293 | ±0.013 | 20/20 |
| BA-30 | V1 frozen | 0.399 | ±0.784 | 2/20 |
| BA-30 | V0 frozen | 4.648 | ±7.762 | 8/20 |
| GEANT | V0 online (original) | 0.013 | ±0.024 | 2/20 |
| GEANT | Dijkstra (static) | 1.183 | ±0.046 | 20/20 |
| GEANT | V1 frozen | 1.667 | ±2.554 | 2/20 |
| GEANT | V0 frozen | 2.094 | ±2.109 | 5/20 |

*Note: All omitted combinations on Toy-6, Abilene, GEANT, BA-15, and BA-30 achieved exactly 0.000% loss.*

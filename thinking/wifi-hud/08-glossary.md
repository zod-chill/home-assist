# 08 — Glossary

Every term used across the wifi-hud docs, in plain English, alphabetical.

**AoA (Angle of Arrival)** — finding a source's direction by comparing the phase of the same wave at two spaced antennas. Research-grade at hobbyist budgets; UWB AoA modules exist.

**Amplitude** — how big a wave's oscillation is; maps to signal power. One half of what CSI measures (the other half is phase).

**Bandwidth** — the width of the frequency slice a signal occupies. Wider bandwidth = finer distance resolution in radar. WiFi 20 MHz → ~7.5 m resolution; a 4 GHz radar sweep → ~4 cm.

**Beamwidth** — the angle over which a directional antenna radiates strongly. Patch ~60–90°, Yagi ~25–40°, horn ~10–20°.

**Beat frequency** — in FMCW radar, the difference between the transmitted chirp and the received echo; proportional to target distance.

**CSI (Channel State Information)** — amplitude + phase of every WiFi subcarrier, measured per packet. A fingerprint of the air between transmitter and receiver; motion changes it.

**dBi** — antenna gain relative to an isotropic radiator. +3 dBi ≈ double the power in the beam direction.

**dBm** — power relative to 1 milliwatt. 0 dBm = 1 mW; −50 dBm is a typical weak WiFi signal; +20 dBm is a typical ESP32 max transmit.

**Decibel (dB)** — a logarithmic ratio. +3 dB = double power, +10 dB = 10×, −3 dB = half.

**Doppler shift** — frequency change of a wave echoed off a moving object. A person walking at 1 m/s shifts 2.4 GHz echoes by ~16 Hz, 60 GHz by ~400 Hz.

**ELINT** — Electronic INTelligence: listening to non-communication emitters (radar, beacons). Our sensor node is ELINT on WiFi.

**FMCW (Frequency-Modulated Continuous Wave)** — radar that sweeps frequency in a chirp and measures echo delay + Doppler. Basis of the LD2410, MR60BHA2, and IWR6843.

**Frequency** — oscillations per second (Hz). WiFi: 2.4 / 5 / 6 GHz. Decides wavelength and how waves interact with objects.

**Gain** — how much an antenna concentrates power in one direction vs spreading it everywhere. Measured in dBi.

**HackRF One** — open-source software-defined radio, 1 MHz–6 GHz, half-duplex, ~20 MHz instantaneous bandwidth. The jammer's engine.

**Horn antenna** — a flared waveguide antenna; high gain (15–20 dBi), narrow beam (10–20°). The "blinding cone" head.

**Jamming** — raising the noise floor so a receiver can't hear its real signal. Decided by J/S at the victim's antenna.

**J/S (Jamming-to-Signal ratio)** — jammer power ÷ signal power at the victim's antenna. >10 dB usually kills the link.

**LLTF / HT-LTF** — the long-training-field symbols inside a WiFi packet whose subcarriers carry the CSI on ESP32. LLTF = legacy (20 MHz), HT-LTF = high-throughput.

**Multipath** — the same signal arriving by several paths (direct + bounces) and interfering. Not noise — it's the signal you measure; motion changes the interference pattern.

**Noise floor** — the background radio energy a receiver can't distinguish from signal. Jamming raises it.

**OFDM (Orthogonal Frequency-Division Multiplexing)** — how WiFi splits a channel into many thin subcarriers. The structure CSI measures.

**Patch antenna** — flat PCB antenna, 6–9 dBi, 60–90° beam. Cheap, mountable, the beacon's workhorse.

**Phase** — where in the wave's cycle it is at an instant. CSI's secret half; shifts by tiny amounts when anything moves millimeters.

**Point cloud** — a list of 3D points (x, y, z, velocity) from a radar. The IWR6843 streams these live; it's the "3D picture of the room."

**RSSI (Received Signal Strength Indicator)** — one number: how loud the WiFi is. Coarse but cheap; the baseline for bearing sweeps.

**SIGINT** — SIGnals INTelligence: learning from signals' existence, shape, direction, behavior — not their content.

**Subcarrier** — one thin frequency slice inside a WiFi OFDM channel. 64 of them in a 20 MHz ESP32 channel; each has its own CSI value.

**UWB (Ultra-Wideband)** — very-wide-bandwidth radio (the "find my keys" tech). Time-of-flight ranging gives ~10 cm accuracy with anchors.

**Wavelength (λ)** — physical length of one wave cycle. λ = speed of light ÷ frequency. 12.5 cm at 2.4 GHz; 5 mm at 60 GHz. Objects smaller than λ blur; bigger ones reflect.

**Yagi antenna** — a boom with director elements; 10–14 dBi, 25–40° beam. The direction-finder and beacon beam.
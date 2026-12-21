# Judge-Facing Field-Instrument Redesign — Review Notes

## Baseline Identified
- **Submitted `main` commit**: `48b30da1326ba1476e87c11254c52a20e3ae8ac6`
- **Preserved tags**: `v2.2.0-presentation-verified` (`48b30da`), `v2.1.0-final-competition-verified` (`6d776df`), `v2.0.0-software`, `v1.0.0-milestone3`
- **Preserved production deployment**: `https://terra-nexus-ai.vercel.app/`
- **Checked prior review artifacts**: Neither `review/farmer-first-overview` nor `TerraNexus-overview.patch` was present on local/remote branches or filesystem at audit start; work proceeded cleanly on `review/judge-field-instrument-redesign`.

## AquaTwin Research Reference (One Paragraph)
AquaTwin demonstrates that a grower or decision-maker understands an irrigation trade-off far faster when water applied and its consequence (cost or crop-stress risk) appear side by side on a single screen rather than separated across tabs or buried inside engineering tables. Adapting that layout principle—without copying AquaTwin's domain, data, or visual design—TerraNexus places policy name, common daily cap, applied litres, and modelled crop-stress hours beside each other under an unmistakable `"72-hour simulation"` badge, visually separated from our `"Recorded hardware"` Arduino Uno `COM6` capture (`ADC 613`, uncalibrated). Putting both quantities together makes it immediately obvious why litres alone is incomplete: under a tight `450 L/day` cap, both schedules use `1,350.0 L` yet still incur `46` modelled stress hours.

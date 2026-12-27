# AssetCopy progress candidate first compile diagnosis
Run [52045503614](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52045503614), job 160924004656, failed before runtime in candidate Java build. Actual javac could not resolve late-added standalone AssetProgressThrottle class from AssetCopy.java line154. Earlier native compile completed; no speed or new UI evidence was measured. Retained old source logic and the previous successful scale52 run; not promoted.

Candidate correction places the exact helper in a nested static class in the existing Activity compilation unit and reruns Gradle tasks for the candidate. All 13 host throttle assertions passed again (52,001 hypothetical progress events coalesced to six). New source SHA-256 eb5c1f76002684d597626f7be0bde6f2d3ffb697b9c1fe1ed133c96890fa683a. Native copy and protection policy unchanged; fresh A/B test required.

Failed evidence artifact 17950104941 SHA-256 8e8f4d49b9061e1896dca15d14bae664c9255a5fb6da0555fdec0f2293ee0d60, 31 ZIP entries CRC verified independently. No binary or APK published.

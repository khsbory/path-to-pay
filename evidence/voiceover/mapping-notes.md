# VoiceOver mapping notes (supervisor, 2026-12-07)
Source: Home Mac VORunnerBridge traces bad.json (trace bad-1796622622) and good.json (good-1796622977), macOS 27.0.1, Safari 27.0.1, voice Alex rate 55, nav VO+Right. Files and SHA-256 verified against MANIFEST.json.
Rule: map only when the utterance names one DOM element unambiguously. Structural announcements (end of ..., article containers, h3 headings without id, plain paragraphs, radio/checkbox label echoes, banner text) stay null.
Positional mappings (role + state + neighbours, no name spoken): bad #16 "collapsed button" -> summary-help (only unnamed aria-expanded button in Order summary); bad #40 "collapsed button" -> coupon-help (only unnamed aria-expanded button after Apply demo coupon).
good: trace starts with VO cursor on "Skip to payment" link; its activation produced an empty utterance (bridge observation), which is omitted from records because the importer requires non-empty text. The good trace therefore covers moves after the skip link: 3 VO+Right moves to Pay.
Counts: bad 56 VO+Right moves from banner to Pay (predicted keyboard path: 24 Tab). good 1 activation + 3 VO+Right (predicted keyboard: 3 keys).

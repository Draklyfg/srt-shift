# Examples

**English** | [简体中文](README.zh-CN.md)

Everything below was run against [`sample.srt`](sample.srt), a
four-cue file spanning ten minutes. The outputs are real, not mocked
up.

The sample's problem, cue by cue: the first line is spoken exactly
when its timestamp says, but the timing slowly slides — by the last
cue at `00:09:58,000`, the line is actually spoken 10 seconds later,
at `00:10:08,000`. That is drift, not a plain offset.

## 1. A constant offset (the wrong fix for this file, on purpose)

```bash
$ srt-shift sample.srt --offset -1.5
4 cue(s) adjusted -> sample.shifted.srt
```

`sample.shifted.srt`:

```srt
1
00:00:03,500 --> 00:00:06,000
Wait — who are you?

2
00:00:06,500 --> 00:00:09,000
You shouldn't be here.

3
00:04:58,500 --> 00:05:01,500
This town ain't big enough for both of us.

4
00:09:56,500 --> 00:09:59,500
Then I guess I'll be leaving.
```

Every cue moved by the same 1.5 s. If the whole file had been off by
a constant, we'd be done — but here the first cue was already right,
so now it's 1.5 s early and the last one is still 8.5 s off. A
constant can't fix a rate problem.

## 2. Anchors (the right fix)

The first cue is correct as-is; the last one belongs 10 s later.
Those are the two anchors:

```bash
$ srt-shift sample.srt \
    --anchor 00:00:05,000 00:00:05,000 \
    --anchor 00:09:58,000 00:10:08,000 \
    -o sample.fixed.srt
4 cue(s) adjusted -> sample.fixed.srt
```

`sample.fixed.srt`:

```srt
1
00:00:05,000 --> 00:00:07,542
Wait — who are you?

2
00:00:08,051 --> 00:00:10,593
You shouldn't be here.

3
00:05:04,975 --> 00:05:08,025
This town ain't big enough for both of us.

4
00:10:08,000 --> 00:10:11,051
Then I guess I'll be leaving.
```

Both anchors land exactly where they were told to (`00:00:05,000`
stays, `00:09:58,000` becomes `00:10:08,000`), and the cues in
between moved by proportionally smaller amounts — cue 3, halfway
through the film, picked up about half the correction. That's the
whole idea: two known-good points, one straight line, everything
else interpolated.

## Try it

```bash
srt-shift sample.srt --offset -1.5
srt-shift sample.srt --anchor 00:00:05,000 00:00:05,000 \
                     --anchor 00:09:58,000 00:10:08,000 \
                     -o sample.fixed.srt
```

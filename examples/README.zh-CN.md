# 示例

[English](README.md) | **简体中文**

下面所有命令都是对 [`sample.srt`](sample.srt) 真实运行的结果，不
是编的。这个样本有 4 条字幕，跨度十分钟。

它的问题是这样的：第一句台词说出的时间跟时间戳完全一致，但时
间轴在慢慢滑——到最后一句 `00:09:58,000` 时，台词实际在
`00:10:08,000` 才说出，晚了 10 秒。这是漂移，不是单纯的偏移。

## 1. 整体平移（故意用错的修法）

```bash
$ srt-shift sample.srt --offset -1.5
4 cue(s) adjusted -> sample.shifted.srt
```

生成的 `sample.shifted.srt`：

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

每条都移动了同样的 1.5 秒。如果整个文件差的都是同一个数，这样
就修完了——但这个文件的第一句本来就是对的，平移后它早了 1.5
秒，最后一句还差 8.5 秒。速率出了问题，常量是修不好的。

## 2. 锚点（正确的修法）

第一句是对的，最后一句应该晚 10 秒。这就是两个锚点：

```bash
$ srt-shift sample.srt \
    --anchor 00:00:05,000 00:00:05,000 \
    --anchor 00:09:58,000 00:10:08,000 \
    -o sample.fixed.srt
4 cue(s) adjusted -> sample.fixed.srt
```

生成的 `sample.fixed.srt`：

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

两个锚点精确落在指定的位置（`00:00:05,000` 不动，`00:09:58,000`
变成 `00:10:08,000`），中间的字幕按比例移动较小的量——第三句在
影片中段，大约吃到了一半的修正量。这就是锚点法的全部道理：两
个已知正确的点、一条直线，其余的按比例插值。

## 自己试

```bash
srt-shift sample.srt --offset -1.5
srt-shift sample.srt --anchor 00:00:05,000 00:00:05,000 \
                     --anchor 00:09:58,000 00:10:08,000 \
                     -o sample.fixed.srt
```

"""Puts the pictures of an .mkv into an .mp4, which a Mac can open, without encoding them again.   mkv_to_mp4.py IN.mkv OUT.mp4
Runs where the film was made: it needs PyAV, as deskfilm.py does."""
import sys
import av


def decode_times(shown):
    """When to decode each frame, for frames in decoding order with these display times. Never later than it is shown."""
    order = sorted(shown)
    late = max((o - s for o, s in zip(order, shown)), default=0)
    return [o - late for o in order]


if __name__ == "__main__":
    source, target = sys.argv[1:]
    with av.open(source) as film:
        times = decode_times([p.pts for p in film.demux(video=0) if p.size])
    with av.open(source) as film, av.open(target, "w") as out:
        old = film.streams.video[0]
        new = out.add_stream_from_template(old) if hasattr(out, "add_stream_from_template") else out.add_stream(template=old)
        for packet, at in zip((p for p in film.demux(old) if p.size), times):
            packet.dts, packet.stream = at, new
            out.mux(packet)
    print(f"{len(times)} frames")

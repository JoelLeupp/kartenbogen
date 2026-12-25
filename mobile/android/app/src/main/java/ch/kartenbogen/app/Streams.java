package ch.kartenbogen.app;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

final class Streams {
    private Streams() {}

    static void copy(InputStream input, OutputStream output) throws IOException {
        byte[] buffer = new byte[64 * 1024];
        for (int count; (count = input.read(buffer)) >= 0; ) output.write(buffer, 0, count);
    }
}

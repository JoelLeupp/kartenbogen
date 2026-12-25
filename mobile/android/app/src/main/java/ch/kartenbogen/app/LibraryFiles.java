package ch.kartenbogen.app;

import android.content.Context;
import android.util.Base64;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import java.util.zip.Deflater;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** The library folder in the private storage of the app. */
final class LibraryFiles {
    private static final String TEMPORARY = ".tmp-";

    private static final class Pending {
        File target;
        File temporary;
        FileOutputStream stream;
    }

    final File root;
    private final Map<Integer, Pending> pending = new HashMap<>();
    private int nextId = 1;

    LibraryFiles(Context context) throws IOException {
        root = new File(context.getFilesDir(), "library").getCanonicalFile();
        if (!root.isDirectory() && !root.mkdirs()) throw new IOException("cannot create " + root);
    }

    /** Resolve a relative path and refuse everything outside the library. */
    File resolve(String path) throws IOException {
        File file = new File(root, path).getCanonicalFile();
        if (!file.toPath().startsWith(root.toPath())) throw new IOException("outside: " + path);
        return file;
    }

    String list(String folder) throws IOException, JSONException {
        JSONArray result = new JSONArray();
        File[] files = resolve(folder).listFiles();
        if (files == null) return result.toString();
        for (File file : files) {
            if (file.getName().startsWith(TEMPORARY)) continue;
            JSONObject entry = new JSONObject();
            entry.put("name", file.getName());
            entry.put("folder", file.isDirectory());
            result.put(entry);
        }
        return result.toString();
    }

    /** Write to a temporary file in the same folder. The target changes only at the end. */
    synchronized int beginWrite(String path) throws IOException {
        Pending write = new Pending();
        write.target = resolve(path);
        File folder = write.target.getParentFile();
        if (folder == null) throw new IOException("no folder: " + path);
        Files.createDirectories(folder.toPath());
        write.temporary = File.createTempFile(TEMPORARY, null, folder);
        write.stream = new FileOutputStream(write.temporary);
        pending.put(nextId, write);
        return nextId++;
    }

    synchronized void append(int id, String base64) throws IOException {
        find(id).stream.write(Base64.decode(base64, Base64.DEFAULT));
    }

    synchronized void finishWrite(int id) throws IOException {
        Pending write = find(id);
        write.stream.getFD().sync();
        write.stream.close();
        replace(write.temporary, write.target);
        pending.remove(id);
    }

    synchronized void cancelWrite(int id) throws IOException {
        Pending write = pending.remove(id);
        if (write == null) return;
        write.stream.close();
        Files.deleteIfExists(write.temporary.toPath());
    }

    void move(String from, String to) throws IOException {
        File target = resolve(to);
        Files.createDirectories(target.getParentFile().toPath());
        replace(resolve(from), target);
    }

    void remove(String path) throws IOException {
        Files.deleteIfExists(resolve(path).toPath());
    }

    /** Pack the whole library. Pictures are already compressed, so speed counts. */
    void zip(OutputStream output) throws IOException {
        List<Path> files;
        try (Stream<Path> tree = Files.walk(root.toPath())) {
            files = tree.filter(Files::isRegularFile)
                    .filter(path -> !path.getFileName().toString().startsWith(TEMPORARY))
                    .sorted()
                    .collect(Collectors.toList());
        }
        try (ZipOutputStream zip = new ZipOutputStream(output)) {
            zip.setLevel(Deflater.BEST_SPEED);
            for (Path file : files) {
                zip.putNextEntry(new ZipEntry("Meine Karten/" + root.toPath().relativize(file)));
                Files.copy(file, zip);
                zip.closeEntry();
            }
        }
    }

    private Pending find(int id) throws IOException {
        Pending write = pending.get(id);
        if (write == null) throw new IOException("unknown write " + id);
        return write;
    }

    private static void replace(File source, File target) throws IOException {
        Files.move(source.toPath(), target.toPath(),
                StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }
}

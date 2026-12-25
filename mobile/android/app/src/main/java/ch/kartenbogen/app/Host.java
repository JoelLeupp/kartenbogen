package ch.kartenbogen.app;

import android.webkit.JavascriptInterface;

import org.json.JSONException;

import java.io.IOException;

/**
 * Functions for the web app, see src/host.ts. Only the files inside the app
 * can call them, because the web view opens no other pages. The methods run on
 * a thread of the web view.
 */
final class Host {
    private final MainActivity activity;
    private final LibraryFiles files;

    Host(MainActivity activity, LibraryFiles files) {
        this.activity = activity;
        this.files = files;
    }

    @JavascriptInterface
    public String list(String folder) throws IOException, JSONException {
        return files.list(folder);
    }

    @JavascriptInterface
    public int beginWrite(String path) throws IOException {
        return files.beginWrite(path);
    }

    @JavascriptInterface
    public void append(int id, String base64) throws IOException {
        files.append(id, base64);
    }

    @JavascriptInterface
    public void finishWrite(int id) throws IOException {
        files.finishWrite(id);
    }

    @JavascriptInterface
    public void cancelWrite(int id) throws IOException {
        files.cancelWrite(id);
    }

    @JavascriptInterface
    public void move(String from, String to) throws IOException {
        files.move(from, to);
    }

    @JavascriptInterface
    public void remove(String path) throws IOException {
        files.remove(path);
    }

    @JavascriptInterface
    public void saveAs(String path, String name) {
        activity.runOnUiThread(() -> activity.saveAs(path, name, "application/pdf"));
    }

    @JavascriptInterface
    public void saveBackup(String name) {
        activity.runOnUiThread(() -> activity.saveAs(null, name, "application/zip"));
    }

    @JavascriptInterface
    public void share(String paths) {
        activity.runOnUiThread(() -> activity.share(paths));
    }

    @JavascriptInterface
    public void print(String path, String name) {
        activity.runOnUiThread(() -> activity.print(path, name));
    }

    @JavascriptInterface
    public String takeShared() throws JSONException {
        return activity.takeShared();
    }
}

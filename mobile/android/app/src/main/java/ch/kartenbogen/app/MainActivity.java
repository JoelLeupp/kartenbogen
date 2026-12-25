package ch.kartenbogen.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Intent;
import android.database.Cursor;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.print.PrintAttributes;
import android.print.PrintManager;
import android.provider.OpenableColumns;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import androidx.core.content.FileProvider;
import androidx.webkit.WebViewAssetLoader;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Shows the web app and connects it with files, printing and other apps. */
public final class MainActivity extends Activity {
    private static final String TAG = "Kartenbogen";
    private static final String ORIGIN = "https://" + WebViewAssetLoader.DEFAULT_DOMAIN;
    private static final int PICK_FILES = 1;
    private static final int SAVE_FILE = 2;
    private static final String STATE_PATH = "savePath";
    private static final String STATE_ZIP = "saveZip";

    private final ExecutorService background = Executors.newSingleThreadExecutor();
    private final List<Uri> shared = new ArrayList<>(); // everything received since the start
    private int sharedTaken;
    private LibraryFiles files;
    private WebView web;
    private ValueCallback<Uri[]> picking;
    private String savePath;
    private boolean saveZip;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        try {
            files = new LibraryFiles(this);
        } catch (IOException error) {
            throw new IllegalStateException(error);
        }
        if (state != null) {
            savePath = state.getString(STATE_PATH);
            saveZip = state.getBoolean(STATE_ZIP);
        } else {
            receive(getIntent());
        }

        web = new WebView(this);
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(getColor(R.color.primary));
        frame.addView(web, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        frame.setOnApplyWindowInsetsListener(MainActivity::keepClearOfBars);
        setContentView(frame);

        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setTextZoom(100);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        web.addJavascriptInterface(new Host(this, files), "KartenbogenHost");
        web.setWebViewClient(new Client());
        web.setWebChromeClient(new Picker());
        web.loadUrl(ORIGIN + "/app/index.html");
    }

    private static WindowInsets keepClearOfBars(View view, WindowInsets insets) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            Insets bars = insets.getInsets(WindowInsets.Type.systemBars()
                    | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return WindowInsets.CONSUMED;
        }
        return view.onApplyWindowInsets(insets);
    }

    WebView webView() {
        return web;
    }

    @Override
    protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString(STATE_PATH, savePath);
        state.putBoolean(STATE_ZIP, saveZip);
    }

    @Override
    protected void onDestroy() {
        background.shutdown();
        web.destroy();
        super.onDestroy();
    }

    @Override
    @SuppressWarnings("deprecation") // the replacement cannot ask the page first
    public void onBackPressed() {
        web.evaluateJavascript("window.kartenbogenBack ? window.kartenbogenBack() : false", used -> {
            if (!"true".equals(used)) moveTaskToBack(true);
        });
    }

    /** Send an event to the web app, see HostEvent in src/host.ts. */
    private void send(String type, String key, String value) {
        JSONObject event = new JSONObject();
        try {
            event.put("type", type);
            if (key != null) event.put(key, value);
        } catch (JSONException error) {
            throw new IllegalStateException(error);
        }
        runOnUiThread(() -> web.evaluateJavascript(
                "window.kartenbogenEvent && window.kartenbogenEvent(" + event + ")", null));
    }

    private void fail(Exception error) {
        Log.e(TAG, "Action failed", error);
        send("failed", "message", String.valueOf(error.getMessage()));
    }

    // Files from other apps ----------------------------------------------------

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if (receive(intent)) send("shared", null, null);
    }

    @SuppressWarnings("deprecation") // the typed variant needs Android 13
    private boolean receive(Intent intent) {
        List<Uri> found = new ArrayList<>();
        if (Intent.ACTION_SEND.equals(intent.getAction())) {
            found.add(intent.getParcelableExtra(Intent.EXTRA_STREAM));
        } else if (Intent.ACTION_SEND_MULTIPLE.equals(intent.getAction())) {
            List<Uri> several = intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM);
            if (several != null) found.addAll(several);
        }
        // Other schemes could point at the private files of this app.
        found.removeIf(uri -> uri == null || !"content".equals(uri.getScheme())
                || (getPackageName() + ".files").equals(uri.getAuthority()));
        synchronized (shared) {
            shared.addAll(found);
        }
        return !found.isEmpty();
    }

    String takeShared() throws JSONException {
        JSONArray result = new JSONArray();
        synchronized (shared) {
            for (; sharedTaken < shared.size(); sharedTaken++) {
                JSONObject entry = new JSONObject();
                entry.put("name", nameOf(shared.get(sharedTaken)));
                entry.put("url", ORIGIN + "/shared/" + sharedTaken);
                result.put(entry);
            }
        }
        return result.toString();
    }

    private String nameOf(Uri uri) {
        String[] columns = {OpenableColumns.DISPLAY_NAME};
        try (Cursor cursor = getContentResolver().query(uri, columns, null, null, null)) {
            if (cursor != null && cursor.moveToFirst() && cursor.getString(0) != null) {
                return cursor.getString(0);
            }
        } catch (RuntimeException error) {
            Log.w(TAG, "No name for a shared file", error);
        }
        return "Scan";
    }

    // Files for other apps -----------------------------------------------------

    /** Let the person choose a place. Without a path the whole library is packed. */
    void saveAs(String path, String name, String type) {
        savePath = path;
        saveZip = path == null;
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType(type)
                .putExtra(Intent.EXTRA_TITLE, name);
        open(intent, SAVE_FILE);
    }

    void share(String paths) {
        try {
            JSONArray list = new JSONArray(paths);
            ArrayList<Uri> uris = new ArrayList<>();
            for (int i = 0; i < list.length(); i++) {
                uris.add(FileProvider.getUriForFile(
                        this, getPackageName() + ".files", files.resolve(list.getString(i))));
            }
            Uri first = uris.get(0);
            Intent intent = new Intent(Intent.ACTION_SEND)
                    .setType(getContentResolver().getType(first))
                    .putExtra(Intent.EXTRA_STREAM, first)
                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            if (uris.size() > 1) {
                intent.setAction(Intent.ACTION_SEND_MULTIPLE)
                        .putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris);
            }
            intent.setClipData(ClipData.newRawUri(null, first));
            startActivity(Intent.createChooser(intent, null));
        } catch (JSONException | IOException | RuntimeException error) {
            fail(error);
        }
    }

    void print(String path, String name) {
        try {
            File file = files.resolve(path);
            getSystemService(PrintManager.class)
                    .print(name, new FilePrinter(file, name), new PrintAttributes.Builder().build());
        } catch (IOException | RuntimeException error) {
            fail(error);
        }
    }

    @SuppressWarnings("deprecation") // the replacement needs a larger library
    private boolean open(Intent intent, int request) {
        try {
            startActivityForResult(intent, request);
            return true;
        } catch (ActivityNotFoundException error) {
            fail(error);
            return false;
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == PICK_FILES && picking != null) {
            picking.onReceiveValue(result == RESULT_OK ? chosen(data) : null);
            picking = null;
        } else if (request == SAVE_FILE && result == RESULT_OK && data != null) {
            Uri target = data.getData();
            String path = savePath;
            boolean zip = saveZip;
            background.execute(() -> copyTo(target, path, zip));
        }
    }

    private static Uri[] chosen(Intent data) {
        if (data == null) return null;
        ClipData several = data.getClipData();
        if (several == null) return data.getData() == null ? null : new Uri[] {data.getData()};
        Uri[] uris = new Uri[several.getItemCount()];
        for (int i = 0; i < uris.length; i++) uris[i] = several.getItemAt(i).getUri();
        return uris;
    }

    private void copyTo(Uri target, String path, boolean zip) {
        try (OutputStream output = getContentResolver().openOutputStream(target, "wt")) {
            if (output == null) throw new IOException("no access to the chosen place");
            if (zip) {
                files.zip(output);
            } else {
                try (InputStream input = new FileInputStream(files.resolve(path))) {
                    Streams.copy(input, output);
                }
            }
        } catch (IOException | RuntimeException error) {
            fail(error);
            return;
        }
        send("saved", "name", nameOf(target));
    }

    // Web view -----------------------------------------------------------------

    private WebResourceResponse openShared(String index) {
        try {
            Uri uri;
            synchronized (shared) {
                uri = shared.get(Integer.parseInt(index));
            }
            InputStream input = getContentResolver().openInputStream(uri);
            return new WebResourceResponse("application/octet-stream", null, input);
        } catch (IOException | RuntimeException error) {
            Log.e(TAG, "Cannot read a shared file", error);
            return null;
        }
    }

    private final class Client extends WebViewClient {
        private final WebViewAssetLoader loader = new WebViewAssetLoader.Builder()
                .addPathHandler("/app/", new WebViewAssetLoader.AssetsPathHandler(MainActivity.this) {
                    @Override
                    public WebResourceResponse handle(String path) {
                        WebResourceResponse response = super.handle("app/" + path);
                        // Module workers are refused without the exact type.
                        if (response != null && path.endsWith("js")) response.setMimeType("text/javascript");
                        if (response != null && path.endsWith(".wasm")) response.setMimeType("application/wasm");
                        return response;
                    }
                })
                .addPathHandler("/files/",
                        new WebViewAssetLoader.InternalStoragePathHandler(MainActivity.this, files.root))
                .addPathHandler("/shared/", MainActivity.this::openShared)
                .build();

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            return loader.shouldInterceptRequest(request.getUrl());
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            return true; // the app has only one page
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            // Missing in web views before 2023, which the app does not support.
            view.evaluateJavascript("typeof [].findLast === 'function'"
                    + " && CSS.supports('selector(:has(a))')", ok -> {
                if (!"true".equals(ok)) {
                    Toast.makeText(MainActivity.this, R.string.web_view_too_old, Toast.LENGTH_LONG).show();
                }
            });
        }
    }

    private final class Picker extends WebChromeClient {
        @Override
        public boolean onShowFileChooser(
                WebView view, ValueCallback<Uri[]> callback, FileChooserParams parameters) {
            if (picking != null) picking.onReceiveValue(null);
            picking = callback;
            Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("*/*")
                    .putExtra(Intent.EXTRA_MIME_TYPES, parameters.getAcceptTypes())
                    .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
            if (open(intent, PICK_FILES)) return true;
            picking = null;
            return false;
        }
    }
}

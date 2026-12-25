package ch.kartenbogen.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.pdf.PdfDocument;
import android.graphics.pdf.PdfRenderer;
import android.os.ParcelFileDescriptor;

import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Test;
import org.junit.runner.RunWith;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

/** Runs the real app once from a scan to the finished sheet, with a drawn scan. */
@RunWith(AndroidJUnit4.class)
public class AppTest {
    private static final long PATIENCE_MS = 180_000;

    private ActivityScenario<MainActivity> scenario;

    @Test
    public void fromScanToSheet() throws Exception {
        File files = InstrumentationRegistry.getInstrumentation().getTargetContext().getFilesDir();
        File library = new File(files, "library");
        File input = new File(library, "test");
        assertTrue(input.mkdirs());
        drawScan(new File(input, "scan.pdf"));

        scenario = ActivityScenario.launch(MainActivity.class);
        until("!!document.querySelector('.empty')");
        screenshot("1-start");
        // Same way as a chosen file: put it into the file field of the page.
        js("fetch('/files/test/scan.pdf').then(r => r.blob()).then(b => {"
                + "const list = new DataTransfer();"
                + "list.items.add(new File([b], 'Testscan.pdf'));"
                + "const field = document.querySelector('input[type=file]');"
                + "field.files = list.files;"
                + "field.dispatchEvent(new Event('change', {bubbles: true})); }); 1");
        until("document.querySelectorAll('.page-row').length === 1 && !document.querySelector('.busy')");
        screenshot("2-scans");
        assertTrue(js("document.querySelector('.page-row').innerText").contains("2 Karten"));

        js("document.querySelector('.page-row').click()");
        until("!!document.querySelector('canvas.detail-picture') && !document.querySelector('.busy')");
        screenshot("3-zuschneiden");
        js("document.querySelector('.bar .main').click()");
        until("document.querySelectorAll('.card img').length === 2");
        until("[...document.querySelectorAll('.card img')].every(i => i.naturalWidth > 100)");
        screenshot("4-karten");
        assertEquals(2, new File(library, "postkarten").listFiles((d, name) -> name.endsWith(".png")).length);

        js("document.querySelectorAll('.card').forEach(card => card.click())");
        until("!!document.querySelector('.panel .main')");
        js("document.querySelector('.panel .main').click()");
        until("document.querySelectorAll('.sheet image').length === 6");
        screenshot("5-bogen");
        js("document.querySelector('.bar .main').click()");
        File sheets = new File(library, "druckbogen");
        long end = System.currentTimeMillis() + PATIENCE_MS;
        while (names(sheets).length == 0 && System.currentTimeMillis() < end) Thread.sleep(200);
        File pdf = names(sheets)[0];
        try (PdfRenderer renderer = new PdfRenderer(
                ParcelFileDescriptor.open(pdf, ParcelFileDescriptor.MODE_READ_ONLY));
                PdfRenderer.Page page = renderer.openPage(0)) {
            assertEquals(1, renderer.getPageCount());
            assertEquals(297 / 25.4 * 72, page.getWidth(), 1.0);
            assertEquals(420 / 25.4 * 72, page.getHeight(), 1.0);
        }
        Thread.sleep(3000);
        screenshot("6-pdf-speichern");
    }

    private static File[] names(File folder) {
        File[] files = folder.listFiles((d, name) -> name.endsWith(".pdf"));
        return files == null ? new File[0] : files;
    }

    /** Two postcards on dark cardboard, as an A4 page with 300 dpi. */
    private static void drawScan(File target) throws Exception {
        Bitmap scan = Bitmap.createBitmap(2480, 3508, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(scan);
        canvas.drawColor(Color.rgb(50, 50, 50));
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        int[] colors = {Color.rgb(200, 95, 18), Color.rgb(90, 80, 170)};
        for (int i = 0; i < 2; i++) {
            int top = 300 + i * 1500;
            paint.setColor(Color.rgb(250, 250, 248));
            canvas.drawRect(new Rect(354, top, 354 + 1772, top + 1181), paint);
            paint.setColor(colors[i]);
            canvas.drawCircle(1240, top + 590, 350, paint);
        }
        PdfDocument document = new PdfDocument();
        PdfDocument.Page page = document.startPage(new PdfDocument.PageInfo.Builder(595, 842, 1).create());
        page.getCanvas().drawBitmap(scan, null, new Rect(0, 0, 595, 842), null);
        document.finishPage(page);
        try (OutputStream output = new FileOutputStream(target)) {
            document.writeTo(output);
        }
        document.close();
    }

    private String js(String script) throws Exception {
        CountDownLatch done = new CountDownLatch(1);
        AtomicReference<String> result = new AtomicReference<>("");
        scenario.onActivity(activity -> activity.webView().evaluateJavascript(script, value -> {
            result.set(value);
            done.countDown();
        }));
        assertTrue("no answer from the page", done.await(60, TimeUnit.SECONDS));
        return result.get();
    }

    private void until(String condition) throws Exception {
        long end = System.currentTimeMillis() + PATIENCE_MS;
        while (!"true".equals(js(condition))) {
            if (System.currentTimeMillis() > end) {
                screenshot("fehler");
                throw new AssertionError(condition + "\n" + js("document.body.innerText"));
            }
            Thread.sleep(200);
        }
    }

    /** The workflow collects the pictures from the data folder of the app. */
    private static void screenshot(String name) throws Exception {
        Thread.sleep(500);
        Bitmap picture = InstrumentationRegistry.getInstrumentation().getUiAutomation().takeScreenshot();
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        picture.compress(Bitmap.CompressFormat.PNG, 100, bytes);
        File folder = InstrumentationRegistry.getInstrumentation().getTargetContext().getExternalFilesDir("bilder");
        try (OutputStream output = new FileOutputStream(new File(folder, name + ".png"))) {
            output.write(bytes.toByteArray());
        }
    }
}

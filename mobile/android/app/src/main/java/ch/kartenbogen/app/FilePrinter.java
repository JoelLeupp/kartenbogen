package ch.kartenbogen.app;

import android.os.Bundle;
import android.os.CancellationSignal;
import android.os.ParcelFileDescriptor;
import android.print.PageRange;
import android.print.PrintAttributes;
import android.print.PrintDocumentAdapter;
import android.print.PrintDocumentInfo;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

/** Hands a finished PDF to the print dialog of Android. */
final class FilePrinter extends PrintDocumentAdapter {
    private final File file;
    private final String name;

    FilePrinter(File file, String name) {
        this.file = file;
        this.name = name;
    }

    @Override
    public void onLayout(PrintAttributes before, PrintAttributes after, CancellationSignal signal,
            LayoutResultCallback callback, Bundle extras) {
        callback.onLayoutFinished(new PrintDocumentInfo.Builder(name + ".pdf")
                .setContentType(PrintDocumentInfo.CONTENT_TYPE_DOCUMENT).build(), false);
    }

    @Override
    public void onWrite(PageRange[] pages, ParcelFileDescriptor target, CancellationSignal signal,
            WriteResultCallback callback) {
        try (InputStream input = new FileInputStream(file);
                OutputStream output = new FileOutputStream(target.getFileDescriptor())) {
            Streams.copy(input, output);
            callback.onWriteFinished(new PageRange[] {PageRange.ALL_PAGES});
        } catch (IOException error) {
            callback.onWriteFailed(error.getMessage());
        }
    }
}

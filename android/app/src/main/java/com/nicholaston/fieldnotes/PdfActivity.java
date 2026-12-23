package com.nicholaston.fieldnotes;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.pdf.PdfRenderer;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.text.InputType;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class PdfActivity extends Activity {
    static final String PATH = "path";
    static final String TITLE = "title";
    static final String PAGE = "page";
    private static final int SAVE = 1;
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final Handler handler = new Handler(Looper.getMainLooper());
    private PdfRenderer renderer;
    private ParcelFileDescriptor descriptor;
    private PdfPageView pageView;
    private TextView titleView;
    private TextView message;
    private Button previous;
    private Button next;
    private Button pageButton;
    private Button save;
    private File cached;
    private String path;
    private volatile boolean destroyed;
    private int count;
    private int current = 1;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        path = getIntent().getStringExtra(PATH);
        if (!AssetPaths.isPdf(path)) {
            Toast.makeText(this, R.string.pdf_open_error, Toast.LENGTH_LONG).show();
            finish();
            return;
        }
        if (state != null) current = state.getInt(PAGE, 1);
        else current = Math.max(1, getIntent().getIntExtra(PAGE, 1));

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(getColor(R.color.fieldnotes_dark));
        LinearLayout top = new LinearLayout(this);
        top.setGravity(Gravity.CENTER_VERTICAL);
        top.setPadding(Ui.dp(root, 6), 0, Ui.dp(root, 6), 0);
        Button back = button(getString(R.string.back));
        back.setOnClickListener(view -> finish());
        top.addView(back);
        titleView = new TextView(this);
        titleView.setText(getIntent().getStringExtra(TITLE));
        titleView.setTextColor(Color.WHITE);
        titleView.setTextSize(16);
        titleView.setSingleLine(true);
        titleView.setEllipsize(android.text.TextUtils.TruncateAt.END);
        titleView.setPadding(Ui.dp(root, 8), 0, Ui.dp(root, 8), 0);
        top.addView(titleView, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        save = button(getString(R.string.save));
        save.setEnabled(false);
        save.setOnClickListener(view -> requestSave());
        top.addView(save);
        root.addView(top, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(root, 56)));

        pageView = new PdfPageView(this);
        pageView.setContentDescription(getString(R.string.pdf_title));
        root.addView(pageView, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        message = new TextView(this);
        message.setText(R.string.loading_pdf);
        message.setTextColor(Color.WHITE);
        message.setPadding(Ui.dp(root, 14), 0, Ui.dp(root, 14), Ui.dp(root, 10));
        message.setGravity(Gravity.CENTER);
        root.addView(message);

        LinearLayout bottom = new LinearLayout(this);
        bottom.setGravity(Gravity.CENTER);
        previous = button(getString(R.string.previous));
        previous.setEnabled(false);
        previous.setOnClickListener(view -> renderPage(current - 1));
        next = button(getString(R.string.next));
        next.setEnabled(false);
        next.setOnClickListener(view -> renderPage(current + 1));
        pageButton = button(getString(R.string.page));
        pageButton.setEnabled(false);
        pageButton.setOnClickListener(view -> choosePage());
        bottom.addView(previous);
        bottom.addView(pageButton);
        bottom.addView(next);
        root.addView(bottom, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(root, 58)));
        setContentView(root);
        Ui.edgeToEdge(this, root);
        open();
    }

    private Button button(String label) {
        Button button = new Button(this);
        button.setText(label);
        button.setContentDescription(label);
        button.setMinHeight(Ui.dp(button, 48));
        button.setAllCaps(false);
        return button;
    }

    private void open() {
        executor.execute(() -> {
            try {
                cached = AssetPaths.copyPdf(this, path);
                descriptor = ParcelFileDescriptor.open(cached, ParcelFileDescriptor.MODE_READ_ONLY);
                renderer = new PdfRenderer(descriptor);
                int pages = renderer.getPageCount();
                handler.post(() -> {
                    if (destroyed) return;
                    count = pages;
                    if (count == 0) {
                        message.setText(R.string.pdf_open_error);
                        return;
                    }
                    save.setEnabled(true);
                    renderPage(current);
                });
            } catch (IOException | SecurityException error) {
                Log.e("Fieldnotes", "Could not open bundled PDF: " + path, error);
                handler.post(() -> {
                    if (!destroyed) message.setText(R.string.pdf_open_error);
                });
            }
        });
    }

    private void renderPage(int requested) {
        if (count == 0) return;
        current = Math.max(1, Math.min(requested, count));
        previous.setEnabled(current > 1);
        next.setEnabled(current < count);
        pageButton.setEnabled(true);
        pageButton.setText(getString(R.string.page_counter, current, count));
        pageButton.setContentDescription(getString(R.string.go_to_page) + ": " + getString(R.string.page_counter, current, count));
        pageView.setContentDescription(getString(R.string.page_accessibility, current, count));
        message.setText(R.string.loading_pdf);
        int index = current - 1;
        executor.execute(() -> {
            if (destroyed || renderer == null) return;
            try (PdfRenderer.Page page = renderer.openPage(index)) {
                float scale = Math.min(2f, 2200f / Math.max(page.getWidth(), page.getHeight()));
                int width = Math.max(1, Math.round(page.getWidth() * scale));
                int height = Math.max(1, Math.round(page.getHeight() * scale));
                Bitmap bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888);
                bitmap.eraseColor(Color.WHITE);
                page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
                handler.post(() -> {
                    if (destroyed) bitmap.recycle();
                    else if (index == current - 1) {
                        pageView.setBitmap(bitmap);
                        message.setText("");
                    } else bitmap.recycle();
                });
            } catch (IllegalArgumentException | IllegalStateException error) {
                Log.e("Fieldnotes", "Could not render PDF page: " + path + ":" + current, error);
                handler.post(() -> {
                    if (!destroyed) message.setText(R.string.pdf_open_error);
                });
            }
        });
    }

    private void choosePage() {
        EditText input = new EditText(this);
        input.setInputType(InputType.TYPE_CLASS_NUMBER);
        input.setText(String.valueOf(current));
        input.setSelectAllOnFocus(true);
        new AlertDialog.Builder(this)
                .setTitle(R.string.go_to_page)
                .setView(input)
                .setNegativeButton(R.string.cancel, null)
                .setPositiveButton(R.string.open, (dialog, which) -> {
                    try {
                        renderPage(Integer.parseInt(input.getText().toString()));
                    } catch (NumberFormatException error) {
                        Toast.makeText(this, R.string.go_to_page, Toast.LENGTH_SHORT).show();
                    }
                }).show();
    }

    @SuppressWarnings("deprecation")
    private void requestSave() {
        if (cached == null) return;
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("application/pdf");
        intent.putExtra(Intent.EXTRA_TITLE, path.substring(path.lastIndexOf('/') + 1));
        try {
            startActivityForResult(intent, SAVE);
        } catch (android.content.ActivityNotFoundException error) {
            Toast.makeText(this, R.string.pdf_save_error, Toast.LENGTH_LONG).show();
        }
    }

    @SuppressWarnings("deprecation")
    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != SAVE || result != RESULT_OK || data == null || data.getData() == null) return;
        Uri destination = data.getData();
        File source = cached;
        if (source == null) return;
        executor.execute(() -> {
            try (InputStream input = new FileInputStream(source);
                 OutputStream output = getContentResolver().openOutputStream(destination)) {
                if (output == null) throw new IOException("The save destination could not be opened.");
                byte[] buffer = new byte[32768];
                int length;
                while ((length = input.read(buffer)) != -1) output.write(buffer, 0, length);
                handler.post(() -> Toast.makeText(this, R.string.pdf_saved, Toast.LENGTH_SHORT).show());
            } catch (IOException | SecurityException error) {
                Log.e("Fieldnotes", "Could not save bundled PDF: " + path, error);
                handler.post(() -> Toast.makeText(this, R.string.pdf_save_error, Toast.LENGTH_LONG).show());
            }
        });
    }

    @Override
    protected void onSaveInstanceState(Bundle state) {
        state.putInt(PAGE, current);
        super.onSaveInstanceState(state);
    }

    @Override
    protected void onDestroy() {
        destroyed = true;
        executor.execute(() -> {
            if (renderer != null) renderer.close();
            if (descriptor != null) {
                try {
                    descriptor.close();
                } catch (IOException error) {
                    Log.w("Fieldnotes", "Could not close PDF file.", error);
                }
            }
        });
        executor.shutdown();
        super.onDestroy();
    }
}

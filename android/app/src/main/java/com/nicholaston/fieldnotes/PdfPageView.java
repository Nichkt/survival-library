package com.nicholaston.fieldnotes;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.view.GestureDetector;
import android.view.MotionEvent;
import android.view.ScaleGestureDetector;
import android.view.View;

final class PdfPageView extends View {
    private final Matrix matrix = new Matrix();
    private final Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG);
    private final GestureDetector gestures;
    private final ScaleGestureDetector scaleDetector;
    private Bitmap bitmap;
    private float scale = 1;
    private float minimum = 1;
    private float panX;
    private float panY;

    PdfPageView(Context context) {
        super(context);
        setBackgroundColor(context.getColor(R.color.fieldnotes_pdf));
        gestures = new GestureDetector(context, new GestureDetector.SimpleOnGestureListener() {
            @Override
            public boolean onDown(MotionEvent event) {
                return true;
            }

            @Override
            public boolean onScroll(MotionEvent first, MotionEvent second, float distanceX, float distanceY) {
                panX -= distanceX;
                panY -= distanceY;
                constrain();
                return true;
            }

            @Override
            public boolean onDoubleTap(MotionEvent event) {
                if (scale > minimum * 1.2f) fit();
                else zoom(minimum * 2, event.getX(), event.getY());
                return true;
            }
        });
        scaleDetector = new ScaleGestureDetector(context, new ScaleGestureDetector.SimpleOnScaleGestureListener() {
            @Override
            public boolean onScale(ScaleGestureDetector detector) {
                zoom(scale * detector.getScaleFactor(), detector.getFocusX(), detector.getFocusY());
                return true;
            }
        });
    }

    void setBitmap(Bitmap next) {
        Bitmap previous = bitmap;
        bitmap = next;
        fit();
        if (previous != null && previous != next && !previous.isRecycled()) previous.recycle();
    }

    @Override
    protected void onSizeChanged(int width, int height, int oldWidth, int oldHeight) {
        super.onSizeChanged(width, height, oldWidth, oldHeight);
        fit();
    }

    @Override
    public boolean onTouchEvent(MotionEvent event) {
        boolean scaled = scaleDetector.onTouchEvent(event);
        boolean gestured = !scaleDetector.isInProgress() && gestures.onTouchEvent(event);
        if (event.getActionMasked() == MotionEvent.ACTION_UP && !scaleDetector.isInProgress()) performClick();
        return scaled || gestured || super.onTouchEvent(event);
    }

    @Override
    public boolean performClick() {
        return super.performClick();
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        if (bitmap != null && !bitmap.isRecycled()) {
            matrix.setScale(scale, scale);
            matrix.postTranslate(panX, panY);
            canvas.drawBitmap(bitmap, matrix, paint);
        }
    }

    private void fit() {
        if (bitmap == null || getWidth() == 0 || getHeight() == 0) return;
        minimum = Math.max(.01f, Math.min((float) getWidth() / bitmap.getWidth(), (float) getHeight() / bitmap.getHeight()));
        scale = minimum;
        panX = (getWidth() - bitmap.getWidth() * scale) / 2;
        panY = (getHeight() - bitmap.getHeight() * scale) / 2;
        invalidate();
    }

    private void zoom(float next, float x, float y) {
        next = Math.max(minimum, Math.min(Math.max(minimum * 4, 4), next));
        float ratio = next / scale;
        panX = x - (x - panX) * ratio;
        panY = y - (y - panY) * ratio;
        scale = next;
        constrain();
    }

    private void constrain() {
        if (bitmap == null) return;
        float width = bitmap.getWidth() * scale;
        float height = bitmap.getHeight() * scale;
        panX = width <= getWidth() ? (getWidth() - width) / 2 : Math.max(getWidth() - width, Math.min(0, panX));
        panY = height <= getHeight() ? (getHeight() - height) / 2 : Math.max(getHeight() - height, Math.min(0, panY));
        invalidate();
    }
}

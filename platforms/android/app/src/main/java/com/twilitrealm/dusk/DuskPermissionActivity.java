package dev.twilitrealm.dusk;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.Settings;

public class DuskPermissionActivity extends Activity {
    private static final int REQUEST_ALL_FILES = 4453;
    private boolean waiting = false;
    private boolean pausedForSettings = false;
    private boolean launched = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R || Environment.isExternalStorageManager()) {
            launchMain();
            return;
        }
        waiting = true;
        try {
            Intent intent = new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                    Uri.parse("package:" + getPackageName()));
            startActivityForResult(intent, REQUEST_ALL_FILES);
        } catch (Exception e) {
            try {
                startActivityForResult(new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION),
                        REQUEST_ALL_FILES);
            } catch (Exception ignored) {
                waiting = false;
                launchMain();
            }
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (waiting && !launched) {
            pausedForSettings = true;
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (pausedForSettings && !launched) {
            pausedForSettings = false;
            waiting = false;
            launchMain();
        } else if (waiting && !launched && Environment.isExternalStorageManager()) {
            waiting = false;
            launchMain();
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_ALL_FILES) {
            waiting = false;
            launchMain();
        }
    }

    private void launchMain() {
        if (launched) {
            return;
        }
        launched = true;
        Intent intent = new Intent(this, DuskActivity.class);
        Intent source = getIntent();
        if (source != null) {
            Bundle extras = source.getExtras();
            if (extras != null) {
                intent.putExtras(extras);
            }
            if (source.getData() != null) {
                intent.setData(source.getData());
            }
        }
        intent.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        startActivity(intent);
        finish();
    }
}

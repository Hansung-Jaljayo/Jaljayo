package com.jaljayo.board.audio

import android.content.res.AssetManager
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import android.os.Handler
import android.os.Looper
import java.nio.ByteBuffer
import java.nio.ByteOrder

// 듣기 알림 소리(11/11, 원본은 GoodNight/outputs/wakeup-chimes): "잘자요"를 알아들었을 때 sounds/wake.wav(02-wood.wav),
// 명령을 알아들었을 때 sounds/understood.wav(wood-understood-dewdrop-notes.wav), 듣다가 그냥 꺼질 때 sounds/off.wav(wood-listening-off.wav). 원본이 작아(최대 0.24~0.28) 최대 0.9로 키워 낸다.
class Chime(assets: AssetManager, private val path: String) {
    private val main = Handler(Looper.getMainLooper())
    private val rate: Int
    private val pcm: ShortArray

    init {
        val b = ByteBuffer.wrap(assets.open(path).use { it.readBytes() }).order(ByteOrder.LITTLE_ENDIAN)
        var r = 48000; var data = ShortArray(0); var p = 12
        while (p + 8 <= b.limit()) {                       // WAV 조각을 차례로 읽는다(fmt: 표본 빈도, data: 16비트 소리)
            val id = String(ByteArray(4) { b.get(p + it) }); val size = b.getInt(p + 4); val body = p + 8
            if (id == "fmt ") r = b.getInt(body + 4)
            if (id == "data") data = ShortArray(size / 2) { b.getShort(body + it * 2) }
            p = body + size + (size and 1)
        }
        val peak = data.maxOfOrNull { kotlin.math.abs(it.toInt()) }?.coerceAtLeast(1) ?: 1
        val gain = 0.9f * Short.MAX_VALUE / peak
        rate = r; pcm = ShortArray(data.size) { (data[it] * gain).toInt().coerceIn(-32768, 32767).toShort() }
    }

    /** 소리 길이(ms). 11/15: 대답을 이 소리가 끝난 뒤에 내려고 쓴다 */
    val durationMs: Long get() = pcm.size * 1000L / rate

    fun play(done: () -> Unit) {
        // 11/21 에코 제거: 소리 길이 열려 있으면 거기로 섞어 낸다
        if (AudioOut.ok) {
            // 11/24: 알림 소리를 낼 때마다 기록을 남긴다(겹침 조사용). 끝 신호는 스피커 지연(LATENCY_MS)까지 지난 뒤에 보낸다
            android.util.Log.i("JaljayoOut", "알림 소리: $path (${durationMs}ms, 함께 나는 소리 ${if (AudioOut.busy) "있음" else "없음"})")
            AudioOut.play(pcm, rate, 1f, chime = true)
            main.postDelayed({ done() }, pcm.size * 1000L / rate + AudioOut.LATENCY_MS + 60)
            return
        }
        val track = try {
            AudioTrack.Builder()
                .setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build())
                .setAudioFormat(AudioFormat.Builder().setSampleRate(rate).setEncoding(AudioFormat.ENCODING_PCM_16BIT).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
                .setTransferMode(AudioTrack.MODE_STATIC).setBufferSizeInBytes(pcm.size * 2).build()
        } catch (e: Exception) { done(); return }
        // 11/14 보드 시험: 소리를 낼 수 없는 상태(다른 소리와 겹침 등)에서 write·play가 예외를 내면 done이 불리지 않아
        // 마이크가 계속 막혔다. 실패해도 반드시 done을 부른다
        try { track.write(pcm, 0, pcm.size); track.play() }
        catch (e: Exception) { try { track.release() } catch (_: Exception) {}; done(); return }
        main.postDelayed({ try { track.stop(); track.release() } catch (_: Exception) {}; done() }, pcm.size * 1000L / rate + 60)
    }
}

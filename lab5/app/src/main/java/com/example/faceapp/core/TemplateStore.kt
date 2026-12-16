package com.example.faceapp.core

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * 本地人脸模板库：注册 / 改名 / 更新特征 / 删除 / 最近邻匹配。
 *
 * 持久化到应用私有目录 `files/templates.json`，App 重启后自动恢复。
 * 只保存姓名、创建时间和 512 维 L2 归一化特征；图像本身不落盘。
 */
data class FaceTemplate(val name: String, val embedding: FloatArray, val createdAt: Long)

data class MatchResult(val name: String, val similarity: Float)

class TemplateStore(context: Context? = null) {

    private val templates = LinkedHashMap<String, FaceTemplate>()
    private val file: File? = context?.applicationContext?.let { File(it.filesDir, "templates.json") }

    init {
        load()
    }

    /** 注册；重名返回 false。embedding 会被拷贝。 */
    @Synchronized
    fun register(name: String, embedding: FloatArray): Boolean {
        if (templates.containsKey(name)) return false
        templates[name] = FaceTemplate(name, embedding.copyOf(), System.currentTimeMillis())
        save()
        return true
    }

    /** 修改注册姓名；新名为空/与旧名相同/重名时失败。 */
    @Synchronized
    fun rename(oldName: String, newName: String): Boolean {
        if (newName.isEmpty() || newName == oldName) return false
        if (templates.containsKey(newName)) return false
        val old = templates.remove(oldName) ?: return false
        templates[newName] = old.copy(name = newName)
        save()
        return true
    }

    /** 更新某人的模板特征（用最近若干帧活体特征平均后调用）。 */
    @Synchronized
    fun updateEmbedding(name: String, embedding: FloatArray): Boolean {
        val old = templates[name] ?: return false
        templates[name] = old.copy(embedding = embedding.copyOf())
        save()
        return true
    }

    @Synchronized
    fun delete(name: String): Boolean {
        val removed = templates.remove(name) != null
        if (removed) save()
        return removed
    }

    @Synchronized
    fun clear() {
        if (templates.isNotEmpty()) {
            templates.clear()
            save()
        }
    }

    @Synchronized
    fun names(): List<String> = templates.keys.toList()

    @Synchronized
    fun size(): Int = templates.size

    /** 与库内所有模板比较，返回相似度最高的（空库返回 null）。 */
    @Synchronized
    fun match(embedding: FloatArray): MatchResult? {
        var best: MatchResult? = null
        for (t in templates.values) {
            val c = cosine(embedding, t.embedding)
            if (best == null || c > best.similarity) best = MatchResult(t.name, c)
        }
        return best
    }

    // ------------------------------------------------------------ 持久化

    private fun load() {
        val f = file ?: return
        if (!f.exists()) return
        runCatching {
            val arr = JSONArray(f.readText())
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                val name = o.optString("name", "").trim()
                if (name.isEmpty()) continue
                val created = o.optLong("createdAt", 0L)
                val ea = o.optJSONArray("embedding") ?: continue
                if (ea.length() != EMBEDDING_DIM) continue
                val emb = FloatArray(EMBEDDING_DIM) { ea.optDouble(it, 0.0).toFloat() }
                if (emb.any { !it.isFinite() }) continue
                templates[name] = FaceTemplate(name, emb, created)
            }
        }
    }

    private fun save() {
        val f = file ?: return
        runCatching {
            val arr = JSONArray()
            for (t in templates.values) {
                val o = JSONObject()
                o.put("name", t.name)
                o.put("createdAt", t.createdAt)
                val ea = JSONArray()
                for (v in t.embedding) ea.put(v.toDouble())
                o.put("embedding", ea)
                arr.put(o)
            }
            val tmp = File(f.parentFile, f.name + ".tmp")
            tmp.writeText(arr.toString())
            if (!tmp.renameTo(f)) {
                f.writeText(arr.toString())
                tmp.delete()
            }
        }
    }

    companion object {
        private const val EMBEDDING_DIM = 512
    }
}

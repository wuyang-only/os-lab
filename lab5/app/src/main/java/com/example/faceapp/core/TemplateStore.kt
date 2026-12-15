package com.example.faceapp.core

/**
 * 本地人脸模板库（内存版）。注册 / 删除 / 最近邻匹配。
 * 第 3 周先存内存；后续可换成 Room/DataStore 持久化。
 */
data class FaceTemplate(val name: String, val embedding: FloatArray, val createdAt: Long)

data class MatchResult(val name: String, val similarity: Float)

class TemplateStore {

    private val templates = LinkedHashMap<String, FaceTemplate>()

    /** 注册；重名返回 false。embedding 会被拷贝。 */
    fun register(name: String, embedding: FloatArray): Boolean {
        if (templates.containsKey(name)) return false
        templates[name] = FaceTemplate(name, embedding.copyOf(), System.currentTimeMillis())
        return true
    }

    fun delete(name: String): Boolean = templates.remove(name) != null

    fun clear() = templates.clear()

    fun names(): List<String> = templates.keys.toList()

    fun size(): Int = templates.size

    /** 与库内所有模板比较，返回相似度最高的（空库返回 null）。 */
    fun match(embedding: FloatArray): MatchResult? {
        var best: MatchResult? = null
        for (t in templates.values) {
            val c = cosine(embedding, t.embedding)
            if (best == null || c > best.similarity) best = MatchResult(t.name, c)
        }
        return best
    }
}

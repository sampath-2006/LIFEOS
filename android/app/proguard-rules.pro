# Keep Kotlinx Serialization and Retrofit DTOs intact in release builds
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.AnnotationsKt
-keepclassmembers class kotlinx.serialization.json.** { *** Companion; }
-keepclasseswithmembers class kotlinx.serialization.json.** { kotlinx.serialization.KSerializer serializer(...); }
-keep,includedescriptorclasses class com.lifeos.core.network.**$$serializer { *; }
-keepclassmembers class com.lifeos.core.network.** { *** Companion; }

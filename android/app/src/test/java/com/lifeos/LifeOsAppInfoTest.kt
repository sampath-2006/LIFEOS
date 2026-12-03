package com.lifeos

import kotlin.test.Test
import kotlin.test.assertEquals

class LifeOsAppInfoTest {
    @Test
    fun baselineMinSdkIsAndroid9() {
        assertEquals(28, LifeOsAppInfo.MIN_SDK)
    }
}

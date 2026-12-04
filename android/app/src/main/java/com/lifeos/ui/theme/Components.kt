package com.lifeos.ui.theme

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

val LifeOsPrimaryGradient = Brush.horizontalGradient(
    colors = listOf(LifeOsColors.AccentOrange, LifeOsColors.AccentTeal)
)

@Composable
fun LifeOsBackdrop(modifier: Modifier = Modifier, content: @Composable BoxScope.() -> Unit) {
    Box(
        modifier = modifier
            .fillMaxSize()
            .background(
                Brush.verticalGradient(
                    colors = listOf(
                        LifeOsColors.BackgroundDeep,
                        LifeOsColors.BackgroundMid,
                        LifeOsColors.BackgroundDeep
                    )
                )
            )
    ) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            drawCircle(
                brush = Brush.radialGradient(
                    colors = listOf(
                        LifeOsColors.AccentOrange.copy(alpha = 0.14f),
                        Color.Transparent
                    ),
                    center = Offset(size.width * 0.12f, size.height * 0.72f),
                    radius = size.width * 0.65f
                ),
                center = Offset(size.width * 0.12f, size.height * 0.72f),
                radius = size.width * 0.65f
            )
            drawCircle(
                brush = Brush.radialGradient(
                    colors = listOf(
                        LifeOsColors.AccentTeal.copy(alpha = 0.14f),
                        Color.Transparent
                    ),
                    center = Offset(size.width * 0.88f, size.height * 0.68f),
                    radius = size.width * 0.65f
                ),
                center = Offset(size.width * 0.88f, size.height * 0.68f),
                radius = size.width * 0.65f
            )
        }
        content()
    }
}

@Composable
fun LifeOsLogoMark(modifier: Modifier = Modifier, size: Dp = 56.dp) {
    Canvas(modifier = modifier.size(size)) {
        val stroke = Stroke(width = this.size.minDimension * 0.14f, cap = StrokeCap.Round)
        val inset = this.size.minDimension * 0.14f
        val arcSize = this.size.copy(
            width = this.size.width - inset * 2f,
            height = this.size.height - inset * 2f
        )
        drawArc(
            brush = Brush.sweepGradient(
                colors = listOf(
                    LifeOsColors.AccentOrange,
                    LifeOsColors.AccentTeal,
                    Color(0xFF7C5CFF),
                    LifeOsColors.AccentOrange
                )
            ),
            startAngle = 0f,
            sweepAngle = 360f,
            useCenter = false,
            topLeft = Offset(inset, inset),
            size = arcSize,
            style = stroke
        )
        drawArc(
            color = LifeOsColors.AccentTeal.copy(alpha = 0.55f),
            startAngle = 35f,
            sweepAngle = 140f,
            useCenter = false,
            topLeft = Offset(inset * 1.5f, inset * 1.5f),
            size = arcSize.copy(
                width = arcSize.width - inset,
                height = arcSize.height - inset
            ),
            style = Stroke(width = this.size.minDimension * 0.08f, cap = StrokeCap.Round)
        )
    }
}

@Composable
fun GlassCard(
    modifier: Modifier = Modifier,
    contentPadding: Dp = 16.dp,
    content: @Composable ColumnScope.() -> Unit
) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(18.dp),
        color = LifeOsColors.SurfaceGlass,
        border = BorderStroke(1.dp, LifeOsColors.BorderGlass)
    ) {
        Column(
            modifier = Modifier.padding(contentPadding),
            content = content
        )
    }
}

@Composable
fun GradientPillButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    isLoading: Boolean = false
) {
    Button(
        onClick = onClick,
        enabled = enabled && !isLoading,
        shape = RoundedCornerShape(50),
        colors = ButtonDefaults.buttonColors(
            containerColor = Color.Transparent,
            disabledContainerColor = LifeOsColors.SurfaceElevated
        ),
        contentPadding = PaddingValues(0.dp),
        modifier = modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = 52.dp)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .defaultMinSize(minHeight = 52.dp)
                .background(
                    brush = if (enabled) {
                        LifeOsPrimaryGradient
                    } else {
                        Brush.horizontalGradient(
                            listOf(LifeOsColors.SurfaceElevated, LifeOsColors.SurfaceElevated)
                        )
                    },
                    shape = RoundedCornerShape(50)
                ),
            contentAlignment = Alignment.Center
        ) {
            if (isLoading) {
                CircularProgressIndicator(
                    modifier = Modifier.size(20.dp),
                    strokeWidth = 2.dp,
                    color = LifeOsColors.TextPrimary
                )
            } else {
                Text(
                    text = text,
                    color = LifeOsColors.TextPrimary,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }
        }
    }
}

@Composable
fun GlassTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    leadingIcon: @Composable (() -> Unit)? = null,
    trailingIcon: @Composable (() -> Unit)? = null,
    visualTransformation: VisualTransformation = VisualTransformation.None,
    keyboardOptions: KeyboardOptions = KeyboardOptions.Default
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        placeholder = { Text(label, color = LifeOsColors.TextSecondary) },
        leadingIcon = leadingIcon,
        trailingIcon = trailingIcon,
        singleLine = true,
        visualTransformation = visualTransformation,
        keyboardOptions = keyboardOptions,
        shape = RoundedCornerShape(28.dp),
        colors = OutlinedTextFieldDefaults.colors(
            focusedContainerColor = LifeOsColors.SurfaceGlass,
            unfocusedContainerColor = LifeOsColors.SurfaceGlass,
            focusedBorderColor = LifeOsColors.AccentTeal,
            unfocusedBorderColor = LifeOsColors.BorderGlass,
            focusedTextColor = LifeOsColors.TextPrimary,
            unfocusedTextColor = LifeOsColors.TextPrimary,
            cursorColor = LifeOsColors.AccentTeal
        ),
        modifier = modifier.fillMaxWidth()
    )
}

@Composable
fun StatusPill(text: String, modifier: Modifier = Modifier, isActive: Boolean = true) {
    val bgColor = if (isActive) LifeOsColors.AccentTealMuted else LifeOsColors.SurfaceElevated
    val borderColor = if (isActive) LifeOsColors.AccentTeal else LifeOsColors.BorderGlass
    val textColor = if (isActive) LifeOsColors.AccentTeal else LifeOsColors.TextSecondary
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(50),
        color = bgColor,
        border = BorderStroke(1.dp, borderColor)
    ) {
        Text(
            text = text,
            color = textColor,
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.Medium,
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 4.dp)
        )
    }
}

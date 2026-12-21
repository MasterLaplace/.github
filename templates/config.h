/**************************************************************************
 * LaplaceTemplate v0.1.0 - The config.h every Laplace repository copies
 *
 * This file is part of the Laplace project that is under the MIT License.
 * https://opensource.org/license/mit
 * Copyright © 2026 by @MasterLaplace, All rights reserved.
 *
 * Copy it into a repository, replace the LAPLACE_TEMPLATE_ prefix with the
 * repository's own, then edit only the identity block above the shared part
 * and the requirements block below it. tools/check-config-header.sh refuses
 * a copy whose shared part has drifted from this file.
 *
 * A requirement includes the other repository's config.h and refuses a version
 * that is too old or of another major:
 *
 *     #if defined(LPL_HAS_FOUNDATION)
 *         #include <lplplugin/config.h>
 *         #if !LPLPLUGIN_COMPATIBLE_WITH(0, 2, 0)
 *             #pragma message("found LplPlugin " LPLPLUGIN_VERSION_STRING)
 *             #if LPLPLUGIN_VERSION_MAJOR != 0
 *                 #error "Written for LplPlugin 0.x: read what broke in its CHANGELOG, then adapt"
 *             #else
 *                 #error "Needs LplPlugin 0.2.0 or later: update ../LplPlugin"
 *             #endif
 *         #endif
 *     #endif
 *
 * @file config.h
 * @brief Who this repository is, how it was built, what it needs, and where it runs.
 *
 * @author @MasterLaplace
 * @version 0.1.0
 * @date 2026-10-05
 **************************************************************************/

/* clang-format off */
#ifndef LAPLACE_TEMPLATE_CONFIG_H_
    #define LAPLACE_TEMPLATE_CONFIG_H_

/**
 * @name Identity
 *
 * The version is written here and nowhere else: the build, the release workflow
 * and CITATION.cff read it from these three lines.
 * @{
 */
#define LAPLACE_TEMPLATE_NAME "LaplaceTemplate"
#define LAPLACE_TEMPLATE_VERSION_MAJOR 0
#define LAPLACE_TEMPLATE_VERSION_MINOR 1
#define LAPLACE_TEMPLATE_VERSION_PATCH 0
/** @} */

/** The shared part, down to the Requirements group: laplace-config v1, from MasterLaplace/.github templates/config.h. */
#define LAPLACE_TEMPLATE_CONFIG_TEMPLATE 1

#ifdef __cplusplus
    #include <cstddef>
    #include <cstdint>
#else
    #include <stddef.h>
    #include <stdint.h>
#endif

#ifndef LAPLACE_CONFIG_UTILS
    #define LAPLACE_CONFIG_UTILS

/**
 * @name Portable macros, defined once per translation unit whichever copies it includes
 * @{
 */
#define LPL_NEED_COMMA struct _
#define LPL_UNUSED(x) (void)(x)

#if defined(__GNUC__) || defined(__clang__)
    #define LPL_ATTRIBUTE(key) __attribute__((key))
    #define LPL_UNUSED_ATTRIBUTE LPL_ATTRIBUTE(unused)
    #define LPL_LIKELY(x)   __builtin_expect(!!(x), 1)
    #define LPL_UNLIKELY(x) __builtin_expect(!!(x), 0)
#else
    #define LPL_ATTRIBUTE(key)
    #define LPL_UNUSED_ATTRIBUTE
    #define LPL_LIKELY(x)   (x)
    #define LPL_UNLIKELY(x) (x)
#endif
/** @} */

/**
 * @name Converting a macro to a string
 * @{
 */
#define LPL_STRINGIFY(x) #x
#define LPL_TOSTRING(x) LPL_STRINGIFY(x)
/** @} */

/** Emits a TODO message during compilation, portably. */
#if defined(_MSC_VER)
    #define LPL_TODO(msg) __pragma(message("TODO: " msg))
#else
    #define LPL_TODO(msg) _Pragma(LPL_STRINGIFY(message ("TODO: " msg)))
#endif

/** Portable null pointer: the C++11 nullptr keyword where it exists. */
#if defined(__cplusplus) && __cplusplus >= 201103L
    #define lpl_nullptr nullptr
#elif !defined(NULL)
    #define lpl_nullptr ((void*)0)
#else
    #define lpl_nullptr NULL
#endif

/** Boolean type and values, for C translation units that did not include <stdbool.h>. */
#if !defined(__bool_true_false_are_defined) && !defined(__cplusplus)
    #define bool _Bool
    #define true 1
    #define false 0
    #define __bool_true_false_are_defined 1
#endif

#if defined __GNUC__ && defined __GNUC_MINOR__
# define __GNUC_PREREQ(maj, min) \
    ((__GNUC__ << 16) + __GNUC_MINOR__ >= ((maj) << 16) + (min))
#elif !defined(__GNUC_PREREQ)
# define __GNUC_PREREQ(maj, min) 0
#endif

/**
 * @name Portable structure packing
 *
 * @code
 * LPL_PACKED(struct MyStruct
 * {
 *     int a;
 *     char b;
 * });
 * @endcode
 * @{
 */
#if defined(_MSC_VER) || defined(_MSVC_LANG)
    #define LPL_PACKED( __Declaration__ ) __pragma(pack(push, 1)) __Declaration__ __pragma(pack(pop))
    #define LPL_PACKED_START __pragma(pack(push, 1))
    #define LPL_PACKED_END   __pragma(pack(pop))
#elif defined(__GNUC__) || defined(__GNUG__)
    #define LPL_PACKED( __Declaration__ ) __Declaration__ __attribute__((__packed__))
    #define LPL_PACKED_START _Pragma("pack(1)")
    #define LPL_PACKED_END   _Pragma("pack()")
#else
    #define LPL_PACKED( __Declaration__ ) __Declaration__
    #define LPL_PACKED_START
    #define LPL_PACKED_END
#endif
/** @} */

#endif /* !LAPLACE_CONFIG_UTILS */


/**
 * @brief Identifies the compiler as LAPLACE_TEMPLATE_COMPILER_<name> and LAPLACE_TEMPLATE_COMPILER_STRING.
 *
 * @details Clang and MinGW both define __GNUC__, so they are tested before GCC.
 */
#if defined(_MSC_VER) && !defined(__clang__)
    #define LAPLACE_TEMPLATE_COMPILER_MSVC
    #define LAPLACE_TEMPLATE_COMPILER_STRING "MSVC"
#elif defined(__clang__)
    #define LAPLACE_TEMPLATE_COMPILER_CLANG
    #define LAPLACE_TEMPLATE_COMPILER_STRING "Clang"
#elif defined(__MINGW32__) || defined(__MINGW64__)
    #define LAPLACE_TEMPLATE_COMPILER_MINGW
    #define LAPLACE_TEMPLATE_COMPILER_STRING "MinGW"
#elif defined(__CYGWIN__)
    #define LAPLACE_TEMPLATE_COMPILER_CYGWIN
    #define LAPLACE_TEMPLATE_COMPILER_STRING "Cygwin"
#elif defined(__GNUC__) || defined(__GNUG__)
    #define LAPLACE_TEMPLATE_COMPILER_GCC
    #define LAPLACE_TEMPLATE_COMPILER_STRING "GCC"
#else
    #error [Config@Distribution]: This compiler is not known to the Laplace config.h template.
#endif


/**
 * @brief Identifies the target system as LAPLACE_TEMPLATE_SYSTEM_<name> and LAPLACE_TEMPLATE_SYSTEM_STRING.
 *
 * @details The Laplace Kernel is tested first: code compiled for it is compiled for it,
 *          whatever the compiler would otherwise suggest. Android is tested before Linux
 *          because it defines __linux__. The kernel target also defines
 *          LAPLACE_TEMPLATE_MODE_STRING, the real-time or standard suffix.
 */
#if defined(__LPL_KERNEL__) || defined(__is_kernel) || (defined(LPL_TARGET_KERNEL) && LPL_TARGET_KERNEL)

    #define LAPLACE_TEMPLATE_SYSTEM_LAPLACE_KERNEL
    #define LAPLACE_TEMPLATE_SYSTEM_STRING "Laplace Kernel"

    #if defined(LPL_KERNEL_REAL_TIME_MODE)
        #define LAPLACE_TEMPLATE_MODE_STRING " (Real-Time)"
    #else
        #define LAPLACE_TEMPLATE_MODE_STRING " (Standard)"
    #endif

#elif defined(_WIN32) || defined(__WIN32__) || defined(__MINGW32__) || defined(__CYGWIN__)

    #define LAPLACE_TEMPLATE_SYSTEM_WINDOWS
    #define LAPLACE_TEMPLATE_SYSTEM_STRING "Windows"

#elif defined(__ANDROID__)

    #define LAPLACE_TEMPLATE_SYSTEM_ANDROID
    #define LAPLACE_TEMPLATE_SYSTEM_STRING "Android"

#elif defined(__linux__) || defined(__linux) || defined(linux)

    #define LAPLACE_TEMPLATE_SYSTEM_LINUX
    #define LAPLACE_TEMPLATE_SYSTEM_STRING "Linux"

#elif defined(__APPLE__)

    #define LAPLACE_TEMPLATE_SYSTEM_MACOS
    #define LAPLACE_TEMPLATE_SYSTEM_STRING "macOS"

#elif defined(__FreeBSD__) || defined(__FreeBSD_kernel__)

    #define LAPLACE_TEMPLATE_SYSTEM_FREEBSD
    #define LAPLACE_TEMPLATE_SYSTEM_STRING "FreeBSD"

#elif defined(__unix) || defined(__unix__)

    #define LAPLACE_TEMPLATE_SYSTEM_UNIX
    #define LAPLACE_TEMPLATE_SYSTEM_STRING "Unix"

#else
    #error [Config@Distribution]: This operating system is not known to the Laplace config.h template.
#endif

#ifndef LAPLACE_TEMPLATE_MODE_STRING
    #define LAPLACE_TEMPLATE_MODE_STRING
#endif


/** Identifies the processor as LAPLACE_TEMPLATE_ARCH_<name> and LAPLACE_TEMPLATE_ARCH_STRING. */
#if defined(__x86_64__) || defined(_M_X64)
    #define LAPLACE_TEMPLATE_ARCH_X64
    #define LAPLACE_TEMPLATE_ARCH_STRING "x86_64"
#elif defined(__aarch64__) || defined(_M_ARM64)
    #define LAPLACE_TEMPLATE_ARCH_ARM64
    #define LAPLACE_TEMPLATE_ARCH_STRING "arm64"
#elif defined(__i386__) || defined(_M_IX86)
    #define LAPLACE_TEMPLATE_ARCH_X86
    #define LAPLACE_TEMPLATE_ARCH_STRING "i686"
#elif defined(__riscv) && (__riscv_xlen == 64)
    #define LAPLACE_TEMPLATE_ARCH_RISCV64
    #define LAPLACE_TEMPLATE_ARCH_STRING "riscv64"
#else
    #define LAPLACE_TEMPLATE_ARCH_UNKNOWN
    #define LAPLACE_TEMPLATE_ARCH_STRING "unknown"
#endif


#ifdef __cplusplus
    #define LAPLACE_TEMPLATE_EXTERN_C extern "C"

    #if __cplusplus >= 202302L
        #define LAPLACE_TEMPLATE_CPP23(_) _
        #define LAPLACE_TEMPLATE_CPP20(_) _
        #define LAPLACE_TEMPLATE_CPP17(_) _
        #define LAPLACE_TEMPLATE_CPP14(_) _
        #define LAPLACE_TEMPLATE_CPP11(_) _
        #define LAPLACE_TEMPLATE_CPP99(_) _
    #elif __cplusplus >= 202002L
        #define LAPLACE_TEMPLATE_CPP23(_)
        #define LAPLACE_TEMPLATE_CPP20(_) _
        #define LAPLACE_TEMPLATE_CPP17(_) _
        #define LAPLACE_TEMPLATE_CPP14(_) _
        #define LAPLACE_TEMPLATE_CPP11(_) _
        #define LAPLACE_TEMPLATE_CPP99(_) _
    #elif __cplusplus >= 201703L
        #define LAPLACE_TEMPLATE_CPP23(_)
        #define LAPLACE_TEMPLATE_CPP20(_)
        #define LAPLACE_TEMPLATE_CPP17(_) _
        #define LAPLACE_TEMPLATE_CPP14(_) _
        #define LAPLACE_TEMPLATE_CPP11(_) _
        #define LAPLACE_TEMPLATE_CPP99(_) _
    #elif __cplusplus >= 201402L
        #define LAPLACE_TEMPLATE_CPP23(_)
        #define LAPLACE_TEMPLATE_CPP20(_)
        #define LAPLACE_TEMPLATE_CPP17(_)
        #define LAPLACE_TEMPLATE_CPP14(_) _
        #define LAPLACE_TEMPLATE_CPP11(_) _
        #define LAPLACE_TEMPLATE_CPP99(_) _
    #elif __cplusplus >= 201103L
        #define LAPLACE_TEMPLATE_CPP23(_)
        #define LAPLACE_TEMPLATE_CPP20(_)
        #define LAPLACE_TEMPLATE_CPP17(_)
        #define LAPLACE_TEMPLATE_CPP14(_)
        #define LAPLACE_TEMPLATE_CPP11(_) _
        #define LAPLACE_TEMPLATE_CPP99(_) _
    #elif __cplusplus >= 199711L
        #define LAPLACE_TEMPLATE_CPP23(_)
        #define LAPLACE_TEMPLATE_CPP20(_)
        #define LAPLACE_TEMPLATE_CPP17(_)
        #define LAPLACE_TEMPLATE_CPP14(_)
        #define LAPLACE_TEMPLATE_CPP11(_)
        #define LAPLACE_TEMPLATE_CPP99(_) _
    #else
        #define LAPLACE_TEMPLATE_CPP23(_)
        #define LAPLACE_TEMPLATE_CPP20(_)
        #define LAPLACE_TEMPLATE_CPP17(_)
        #define LAPLACE_TEMPLATE_CPP14(_)
        #define LAPLACE_TEMPLATE_CPP11(_)
        #define LAPLACE_TEMPLATE_CPP99(_)
    #endif

    /**
     * @brief Keeps its argument only when the C++ standard in use is at least @p version.
     *
     * @code
     * void func() LAPLACE_TEMPLATE_CPP14([[deprecated]]);
     * void func() LAPLACE_TEMPLATE_CPP([[deprecated]], 14);
     * @endcode
     */
    #define LAPLACE_TEMPLATE_CPP(_, version) LAPLACE_TEMPLATE_CPP##version(_)

#else
    #define LAPLACE_TEMPLATE_EXTERN_C extern

    #define LAPLACE_TEMPLATE_CPP23(_)
    #define LAPLACE_TEMPLATE_CPP20(_)
    #define LAPLACE_TEMPLATE_CPP17(_)
    #define LAPLACE_TEMPLATE_CPP14(_)
    #define LAPLACE_TEMPLATE_CPP11(_)
    #define LAPLACE_TEMPLATE_CPP99(_)
    #define LAPLACE_TEMPLATE_CPP(_, version)
#endif

/**
 * @name Portable import / export macros for each module
 *
 * Windows compilers need specific (and different) keywords for export and import, and
 * Visual C++ also needs warning C4251 turned off. GCC 4 and later mark symbols visible
 * with one keyword used for both directions; older GCC cannot hide symbols at all, so
 * everything is exported.
 * @{
 */
#if defined(LAPLACE_TEMPLATE_SYSTEM_WINDOWS)

    #define LAPLACE_TEMPLATE_API_EXPORT LAPLACE_TEMPLATE_EXTERN_C __declspec(dllexport)
    #define LAPLACE_TEMPLATE_API_IMPORT LAPLACE_TEMPLATE_EXTERN_C __declspec(dllimport)

    #ifdef _MSC_VER

        #pragma warning(disable : 4251)

    #endif

#elif defined(__GNUC__) && __GNUC__ >= 4

    #define LAPLACE_TEMPLATE_API_EXPORT LAPLACE_TEMPLATE_EXTERN_C __attribute__ ((__visibility__ ("default")))
    #define LAPLACE_TEMPLATE_API_IMPORT LAPLACE_TEMPLATE_EXTERN_C __attribute__ ((__visibility__ ("default")))

#else

    #define LAPLACE_TEMPLATE_API_EXPORT LAPLACE_TEMPLATE_EXTERN_C
    #define LAPLACE_TEMPLATE_API_IMPORT LAPLACE_TEMPLATE_EXTERN_C

#endif
/** @} */


/**
 * @name Portable entry point
 *
 * Windows GUI programs enter through WinMain, Android through android_main with no
 * main function at all, and macOS through a Unix main that also receives the Apple
 * strings. Every other platform uses the standard main.
 * @{
 */
#ifdef LAPLACE_TEMPLATE_SYSTEM_WINDOWS

    #define LAPLACE_TEMPLATE_GUI_MAIN(hInstance, hPrevInstance, lpCmdLine, nCmdShow) WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow)
    #define LAPLACE_TEMPLATE_MAIN(ac, av, env) main(int ac, char *av[], char *env[])

#elif defined(LAPLACE_TEMPLATE_SYSTEM_ANDROID)

    #define LAPLACE_TEMPLATE_GUI_MAIN(app) android_main(struct android_app* app)
    #define LAPLACE_TEMPLATE_MAIN

#elif defined(LAPLACE_TEMPLATE_SYSTEM_MACOS)

    #define LAPLACE_TEMPLATE_MAIN(ac, av, env, apple) main(int ac, char *av[], char *env[], char *apple[])

#else

    #define LAPLACE_TEMPLATE_MAIN(ac, av, env) main(int ac, char *av[], char *env[])
#endif
/** @} */

/** LAPLACE_TEMPLATE_DEBUG and LAPLACE_TEMPLATE_DEBUG_STRING, from the usual debug flags (LPL_DEBUG included) and NDEBUG. */
#if (defined(_DEBUG) || defined(DEBUG) || defined(LPL_DEBUG)) && !defined(NDEBUG)

    #define LAPLACE_TEMPLATE_DEBUG
    #define LAPLACE_TEMPLATE_DEBUG_STRING "Debug"

#else
    #define LAPLACE_TEMPLATE_DEBUG_STRING "Release"
#endif

/**
 * @name Portable deprecation markers
 *
 * @code
 * LAPLACE_TEMPLATE_DEPRECATED void func();
 * struct LAPLACE_TEMPLATE_DEPRECATED MyStruct { ... };
 * enum LAPLACE_TEMPLATE_DEPRECATED MyEnum { ... };
 * enum MyEnum {
 *     MyEnum1 = 0,
 *     MyEnum2 LAPLACE_TEMPLATE_DEPRECATED,
 *     MyEnum3
 * };
 * class LAPLACE_TEMPLATE_DEPRECATED MyClass { ... };
 * @endcode
 * @{
 */
#ifdef LAPLACE_TEMPLATE_DISABLE_DEPRECATION

    #define LAPLACE_TEMPLATE_DEPRECATED
    #define LAPLACE_TEMPLATE_DEPRECATED_MSG(message)
    #define LAPLACE_TEMPLATE_DEPRECATED_VMSG(version, message)

#elif defined(__cplusplus) && (__cplusplus >= 201402)

    #define LAPLACE_TEMPLATE_DEPRECATED [[deprecated]]
    #define LAPLACE_TEMPLATE_DEPRECATED_MSG(message) [[deprecated(message)]]
    #define LAPLACE_TEMPLATE_DEPRECATED_VMSG(version, message) [[deprecated("since " # version ". " message)]]

#elif defined(LAPLACE_TEMPLATE_COMPILER_MSVC) && (_MSC_VER >= 1900)

    #define LAPLACE_TEMPLATE_DEPRECATED __declspec(deprecated)
    #define LAPLACE_TEMPLATE_DEPRECATED_MSG(message) __declspec(deprecated(message))
    #define LAPLACE_TEMPLATE_DEPRECATED_VMSG(version, message) __declspec(deprecated("since " # version ". " message))

#elif defined(__GNUC__) && __GNUC_PREREQ(4, 9)

    #define LAPLACE_TEMPLATE_DEPRECATED __attribute__((deprecated))
    #define LAPLACE_TEMPLATE_DEPRECATED_MSG(message) __attribute__((deprecated(message)))
    #define LAPLACE_TEMPLATE_DEPRECATED_VMSG(version, message) __attribute__((deprecated("since " # version ". " message)))

#else

    #define LAPLACE_TEMPLATE_DEPRECATED
    #define LAPLACE_TEMPLATE_DEPRECATED_MSG(message)
    #define LAPLACE_TEMPLATE_DEPRECATED_VMSG(version, message)
#endif
/** @} */

/**
 * @name Stubs: a function declared before it is written
 *
 * A scaffold declares its API before the bodies exist. A stub that returned a plausible
 * default would look like a working feature in every test that touches it, so an unwritten
 * body stops the program where it stands instead, and names the issue that will write it.
 * The text starts with that issue: "#317 ..." for one of this repository, "LplKernel#350 ..."
 * for one of another.
 *
 * @code
 * LAPLACE_TEMPLATE_STUB("#317 haptic pulse") void haptic_pulse(int actuator);
 *
 * void haptic_pulse(int actuator)
 * {
 *     LAPLACE_TEMPLATE_NOT_IMPLEMENTED("#317 map the world position to the nearest actuator");
 * }
 * @endcode
 *
 * tools/scaffold-census.py counts both markers, per class and per namespace, with the issues
 * they cite.
 * @{
 */

/** A function that never returns, in C++11, C11 and C23, hosted or freestanding. */
#if defined(__cplusplus) && __cplusplus >= 201103L
    #define LAPLACE_TEMPLATE_NORETURN [[noreturn]]
#elif defined(__STDC_VERSION__) && __STDC_VERSION__ >= 201112L && __STDC_VERSION__ < 202311L
    #define LAPLACE_TEMPLATE_NORETURN _Noreturn
#elif defined(__GNUC__) || defined(__clang__)
    #define LAPLACE_TEMPLATE_NORETURN __attribute__((__noreturn__))
#elif defined(_MSC_VER)
    #define LAPLACE_TEMPLATE_NORETURN __declspec(noreturn)
#else
    #define LAPLACE_TEMPLATE_NORETURN
#endif

/**
 * @brief Stops the program at a stub, saying where it stands and what is missing.
 *
 * Declared here and defined once by each repository, with the way that repository fails:
 * a panic in ring 0 for LplKernel, lpl::core::detail::assertFail on the host for LplPlugin.
 * It never returns, in a release build as in a debug one.
 *
 * @param file The stub's source file, from __FILE__.
 * @param line The stub's line, from __LINE__.
 * @param what What is missing, starting with the issue that will write it.
 */
LAPLACE_TEMPLATE_EXTERN_C LAPLACE_TEMPLATE_NORETURN void LAPLACE_TEMPLATE_not_implemented(const char *file, int line, const char *what);

/**
 * @brief Fails loudly, at run time, in the body of a function that is not written yet.
 *
 * @details Unlike an assertion, it stays in a release build: the state it marks is one the
 *          program reaches on purpose, until the body is written. The handler never returns,
 *          so a function that returns a value needs no placeholder return after it. Compiles
 *          in C11 and C++, hosted or freestanding: it needs no libc.
 *
 * @param what A string literal (anything else does not compile), starting with the issue:
 *             "#317 map the world position to the nearest actuator".
 */
#define LAPLACE_TEMPLATE_NOT_IMPLEMENTED(what) LAPLACE_TEMPLATE_not_implemented(__FILE__, __LINE__, "" what)

/**
 * @brief Marks the declaration of a function not written yet, so that every call to it warns at compile time.
 *
 * @details The warning is the compiler's deprecation warning, "not implemented: " followed by
 *          @p msg: [[deprecated]] in C++14 and C23, __attribute__((deprecated)) with GCC and
 *          Clang before those, nothing with other compilers. The declaration and the definition
 *          do not warn; each call does. Defining LAPLACE_TEMPLATE_DISABLE_STUB_WARNINGS removes
 *          the attribute.
 *
 *          A build with -Werror, such as LplPlugin's set_warnings("allextra", "error"), turns
 *          each call into an error, unless it also passes -Wno-error=deprecated-declarations
 *          or defines LAPLACE_TEMPLATE_DISABLE_STUB_WARNINGS.
 *
 * @param msg A string literal, starting with the issue: "#317 haptic pulse".
 */
#if defined(LAPLACE_TEMPLATE_DISABLE_STUB_WARNINGS)
    #define LAPLACE_TEMPLATE_STUB(msg)
#elif (defined(__cplusplus) && __cplusplus >= 201402L) || (defined(__STDC_VERSION__) && __STDC_VERSION__ >= 202311L)
    #define LAPLACE_TEMPLATE_STUB(msg) [[deprecated("not implemented: " msg)]]
#elif defined(__GNUC__) || defined(__clang__)
    #define LAPLACE_TEMPLATE_STUB(msg) __attribute__((deprecated("not implemented: " msg)))
#else
    #define LAPLACE_TEMPLATE_STUB(msg)
#endif
/** @} */

/**
 * @name Version
 *
 * The version packs into one integer the way Vulkan's VK_MAKE_API_VERSION does: 7 bits
 * of major, 10 of minor and 12 of patch. Unlike Vulkan's, the macro has no cast, so it
 * also works inside #if, which is where a repository checks the version of another.
 *
 * @code
 * #if !OTHER_COMPATIBLE_WITH(0, 3, 0)
 *     #error "This needs the other repository at 0.3.0 or a later 0.x"
 * #endif
 * @endcode
 * @{
 */
#define LAPLACE_TEMPLATE_MAKE_VERSION(major, minor, patch) (((major) << 22) | ((minor) << 12) | (patch))

#define LAPLACE_TEMPLATE_VERSION \
        LAPLACE_TEMPLATE_MAKE_VERSION(LAPLACE_TEMPLATE_VERSION_MAJOR, LAPLACE_TEMPLATE_VERSION_MINOR, \
                                      LAPLACE_TEMPLATE_VERSION_PATCH)

/** At least this version. */
#define LAPLACE_TEMPLATE_PREREQ_VERSION(major, minor, patch) \
        (LAPLACE_TEMPLATE_VERSION >= LAPLACE_TEMPLATE_MAKE_VERSION(major, minor, patch))

/** At least this version, and the same major: a new major is a break, never accepted in silence. */
#define LAPLACE_TEMPLATE_COMPATIBLE_WITH(major, minor, patch) \
        (LAPLACE_TEMPLATE_VERSION_MAJOR == (major) && LAPLACE_TEMPLATE_PREREQ_VERSION(major, minor, patch))

#define LAPLACE_TEMPLATE_VERSION_STRING \
        LPL_TOSTRING(LAPLACE_TEMPLATE_VERSION_MAJOR) "." \
        LPL_TOSTRING(LAPLACE_TEMPLATE_VERSION_MINOR) "." \
        LPL_TOSTRING(LAPLACE_TEMPLATE_VERSION_PATCH)
/** @} */

/**
 * @name Build stamp
 *
 * What the source cannot know: the commit it was built from and the build it went into
 * (a profile and a mode, such as "server.debug"). A build passes them with -D to the one
 * translation unit that prints them, so a new commit does not recompile every file.
 * @{
 */
#ifndef LAPLACE_TEMPLATE_COMMIT
    #define LAPLACE_TEMPLATE_COMMIT "unknown"
#endif

#ifndef LAPLACE_TEMPLATE_BUILD
    #define LAPLACE_TEMPLATE_BUILD "unknown"
#endif
/** @} */

/** Compile-time configuration, one KEY=value per line. */
#define LAPLACE_TEMPLATE_CONFIG_STRING \
        "LAPLACE_TEMPLATE_VERSION=" LAPLACE_TEMPLATE_VERSION_STRING "+" LAPLACE_TEMPLATE_BUILD " " LAPLACE_TEMPLATE_COMMIT "\n" \
        "LAPLACE_TEMPLATE_SYSTEM=" LAPLACE_TEMPLATE_SYSTEM_STRING LAPLACE_TEMPLATE_MODE_STRING "\n" \
        "LAPLACE_TEMPLATE_ARCH=" LAPLACE_TEMPLATE_ARCH_STRING "\n" \
        "LAPLACE_TEMPLATE_COMPILER=" LAPLACE_TEMPLATE_COMPILER_STRING "\n" \
        "LAPLACE_TEMPLATE_DEBUG=" LAPLACE_TEMPLATE_DEBUG_STRING "\n"

/** @name Requirements: what this repository needs, checked by the compiler whatever the build system @{ */
/** @} */

#endif /* !LAPLACE_TEMPLATE_CONFIG_H_ */
/* clang-format on */
